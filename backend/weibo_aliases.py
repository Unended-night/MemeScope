"""Evidence-backed literal aliases for annual matching; never edit the catalog."""

ALIAS_EVIDENCE = {
    'm149': {
        'alias': '退！退！退！',
        'original_alias': '退退退',
        'match_type': 'exact_literal',
        'source_id': '5348998107894771',
        'source_url': 'https://m.weibo.cn/detail/5348998107894771',
        'receipt_path': 'data/weibo_year/responses/47999fbec168444cad9fe902b171a58a.json',
        'receipt_lines': '69-76',
        'published_at': '2026-09-30T23:59:00+08:00',
        'observed_at': '2026-10-26T01:00:53.633934+08:00',
        'reason': '已保存真实回执正文含完整“退！退！退！”，仅补充“退退退”的这一标点词形；不匹配单字“退”或推测其他变体。',
    },
}


def alias_evidence(item):
    """Return fresh metadata only for the explicitly evidenced original alias."""
    evidence = ALIAS_EVIDENCE.get(item['id'])
    if evidence and evidence['original_alias'] in item['aliases']:
        return [dict(evidence)]
    return []


def effective_aliases(item):
    """Preserve original aliases and append only saved, exact literal evidence."""
    aliases = list(item['aliases'])
    for evidence in alias_evidence(item):
        if evidence['alias'] not in aliases:
            aliases.append(evidence['alias'])
    return aliases
