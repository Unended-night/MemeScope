"""Durable evidence for three reproducible *offline preparation* conflicts only.

The caller holds the campaign writer lock and has already checked every receipt,
original/preview binding and outcome. This module never imports into a database,
changes state/receipts, skips a fetch, or creates an ACK. Run before apply with no
reason to replay existing evidence; after a whitelisted apply exception, supply
its reason and enabled=True to reproduce with genuine prepare_receipts first.

An injected prepare must be the same genuine preparation function (or a wrapper
around it), not an import/apply function. Injection avoids module-loader ambiguity.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re

SCHEMA = 'memescope.tieba.receipt-quarantine.v1'
REASONS = frozenset({'conflicting_source_publication_day',
                     'conflicting_source_relationship', 'conflicting_native_post_id'})
TASK_FIELDS = frozenset({'task_id', 'kind', 'query_id', 'keyword', 'meme_ids', 'page', 'thread_id'})
PREVIEW_FIELDS = frozenset({'preview_key', 'original_task_id', 'original_receipt', 'original_bindings'})


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def task_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{16}-[0-9]{10}', value):
        raise ValueError('quarantine_invalid_task_id')
    return value


def contained(folder, relative):
    if (not isinstance(relative, str) or not relative or '\x00' in relative
            or PureWindowsPath(relative).drive or PureWindowsPath(relative).root
            or any(part in {'', '.', '..'} for part in relative.replace('\\', '/').split('/'))):
        raise ValueError('quarantine_path_not_relative')
    # Accept the existing Windows receipt-ref spelling without rewriting it.
    parts = relative.replace('\\', '/').split('/')
    if any(':' in part or PureWindowsPath(part).is_reserved() or part.endswith((' ', '.')) for part in parts):
        raise ValueError('quarantine_path_not_relative')
    path = folder.joinpath(*parts).resolve()
    if not path.is_relative_to(folder) or path == folder:
        raise ValueError('quarantine_path_outside_campaign')
    return path


def checked_ref(folder, value, *, read=True):
    if (not isinstance(value, dict) or set(value) != {'path', 'sha256'}
            or not isinstance(value['sha256'], str)
            or not re.fullmatch(r'[0-9a-f]{64}', value['sha256'])):
        raise ValueError('quarantine_invalid_receipt_ref')
    path = contained(folder, value['path'])
    if path.suffix.lower() != '.json':
        raise ValueError('quarantine_requires_json_receipt')
    if read and digest(path.read_bytes()) != value['sha256']:
        raise ValueError('quarantine_receipt_digest_mismatch')
    return path


def checked_task(folder, value):
    if not isinstance(value, dict):
        raise ValueError('quarantine_invalid_task')
    kind = value.get('kind')
    required = TASK_FIELDS | (PREVIEW_FIELDS if kind == 'preview' else frozenset())
    if set(value) != required or kind not in {'detail', 'preview'}:
        raise ValueError('quarantine_invalid_task_fields')
    task_id(value['task_id'])
    if (type(value['page']) is not int or value['page'] < 1
            or not isinstance(value['query_id'], str) or not value['query_id']
            or not isinstance(value['keyword'], str)
            or not isinstance(value['meme_ids'], list)
            or not value['meme_ids'] or any(not isinstance(x, str) or not x for x in value['meme_ids'])
            or len(set(value['meme_ids'])) != len(value['meme_ids'])):
        raise ValueError('quarantine_invalid_task_identity')
    if not isinstance(value['thread_id'], str) or not re.fullmatch(r'[1-9][0-9]{0,31}', value['thread_id']):
        raise ValueError('quarantine_invalid_thread_identity')
    if kind == 'preview':
        if value['preview_key'] != f"{value['thread_id']}:{value['page']}":
            raise ValueError('quarantine_invalid_preview_identity')
        task_id(value['original_task_id'])
        checked_ref(folder, value['original_receipt'], read=False)
        bindings = value['original_bindings']
        if not isinstance(bindings, list) or not bindings:
            raise ValueError('quarantine_invalid_original_bindings')
        for binding in bindings:
            if not isinstance(binding, dict) or set(binding) != {'original_task_id', 'original_receipt'}:
                raise ValueError('quarantine_invalid_original_bindings')
            task_id(binding['original_task_id'])
            checked_ref(folder, binding['original_receipt'], read=False)
        if {'original_task_id': value['original_task_id'], 'original_receipt': value['original_receipt']} not in bindings:
            raise ValueError('quarantine_invalid_original_bindings')
    return deepcopy(value)


def _reproduce(paths, catalog, reason, prepare):
    if prepare is None:
        from scripts.import_tieba_year import prepare_receipts
        prepare = prepare_receipts
    try:
        prepare(paths, catalog=catalog)
    except ValueError as exc:
        # The original preparation and _merge frames must both be present, even
        # when an injected wrapper has the same exception string as a DB failure.
        preparation_file = None
        merge_origin = False
        trace = exc.__traceback__
        while trace is not None:
            code = trace.tb_frame.f_code
            source = Path(code.co_filename).resolve()
            if code.co_name == 'prepare_receipts' and source.name == 'import_tieba_year.py':
                preparation_file = source
            if code.co_name == '_merge' and source == preparation_file:
                merge_origin = True
            trace = trace.tb_next
        if exc.args == (reason,) and merge_origin:
            return
        raise ValueError('quarantine_conflict_reason_or_phase_not_reproduced') from None
    raise ValueError('quarantine_conflict_not_reproduced')


def quarantine_receipt(folder, *, saved, input_refs, catalog, reason=None,
                       enabled=False, prepare=None):
    """Return a pure receipt_quarantined event, or None when not authorized.

    saved is the current plan receipt entry, not the scheduler's action-bearing
    task view. input_refs is the exact ordered, path-deduplicated apply input,
    with the current saved receipt first. Existing proof is always validated and
    reproduced even with the creation flag off. Errors are hard stops.
    """
    folder = Path(folder).resolve()
    if not isinstance(saved, dict) or not isinstance(saved.get('task'), dict):
        raise ValueError('quarantine_requires_saved_item')
    ident = task_id(saved['task'].get('task_id'))
    proof_relative = 'quarantines/' + ident + '.json'
    proof_path = contained(folder, proof_relative)
    existing = proof_path.read_bytes() if proof_path.exists() else None
    if saved.get('status') not in {'saved', 'quarantined'}:
        raise ValueError('quarantine_requires_saved_not_imported_receipt')
    if existing is None and saved['status'] == 'quarantined':
        raise ValueError('quarantine_missing_existing_proof')
    if existing is None and (enabled is not True or reason is None):
        return None
    if reason is not None and reason not in REASONS:
        raise ValueError('quarantine_reason_not_allowed')
    if existing is not None:
        try:
            observed = json.loads(existing)
        except (ValueError, UnicodeError):
            raise ValueError('quarantine_invalid_existing_proof') from None
        if not isinstance(observed, dict) or observed.get('reason') not in REASONS:
            raise ValueError('quarantine_invalid_existing_proof')
        if reason is not None and reason != observed['reason']:
            raise ValueError('quarantine_existing_reason_mismatch')
        reason = observed['reason']
    if not isinstance(catalog, list):
        raise ValueError('quarantine_requires_explicit_catalog')
    task = checked_task(folder, saved['task'])
    saved_ref = deepcopy(saved.get('receipt'))
    checked_ref(folder, saved_ref)
    if not isinstance(input_refs, list) or not input_refs or input_refs[0] != saved_ref:
        raise ValueError('quarantine_requires_exact_saved_first_input')
    refs = deepcopy(input_refs)
    paths = [checked_ref(folder, ref) for ref in refs]
    if len(set(paths)) != len(paths):
        raise ValueError('quarantine_requires_deduplicated_input_paths')
    proof = {'schema': SCHEMA, 'task': task, 'saved_ref': saved_ref,
             'input_refs': refs, 'reason': reason, 'catalog_sha256': digest(canonical(catalog))}
    expected = canonical(proof)
    if existing is not None and existing != expected:
        raise ValueError('quarantine_existing_proof_mismatch')
    proof_ref = {'path': proof_relative, 'sha256': digest(expected)}
    if saved['status'] == 'quarantined' and saved.get('quarantine') != {'reason': reason, 'proof': proof_ref}:
        raise ValueError('quarantine_saved_proof_binding_mismatch')
    _reproduce(paths, catalog, reason, prepare)
    # Preparation must have used these immutable bytes. A changed receipt or
    # catalog cannot become evidence merely because it threw the desired string.
    for ref in refs:
        checked_ref(folder, ref)
    if digest(canonical(catalog)) != proof['catalog_sha256']:
        raise ValueError('quarantine_catalog_changed_during_prepare')
    if existing is None:
        proof_path.parent.mkdir(parents=True, exist_ok=True)
        # Re-resolve after mkdir to reject a replaced/symlinked proof directory.
        if contained(folder, proof_relative) != proof_path:
            raise ValueError('quarantine_proof_path_changed')
        try:
            with proof_path.open('xb') as handle:
                handle.write(expected)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError:
            pass  # Another creator never authorizes an overwrite.
    # An earlier crash may have left complete bytes before its fsync returned.
    # Open for flushing, but never write or normalize an existing proof.
    with proof_path.open('r+b') as handle:
        if handle.read() != expected:
            raise ValueError('quarantine_existing_proof_mismatch')
        os.fsync(handle.fileno())
    if os.name != 'nt':
        descriptor = os.open(proof_path.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    return {'type': 'receipt_quarantined', 'task_id': ident,
            'receipt_sha256': saved_ref['sha256'], 'proof': proof_ref, 'reason': reason}
