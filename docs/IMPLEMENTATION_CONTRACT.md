# MemeScope implementation contract

Three pages: catalog, 3D atlas, semantic analysis. React/TypeScript + FastAPI + SQLite. Source catalog is user's 150个梗.xlsx, do not invent historical provenance. All statistics distinguish real and demo; missing real stats are null, not fake zero heat. Harmful use means vulgar/degrading/attacking use, NOT every internet meme use. Labels: normal, benign_meme, harmful, uncertain.

## API (same-origin /api)
- GET /api/status -> {catalog_count, real_posts, real_comments, demo_posts, demo_comments, llm_configured, source_workbook, crawler:{installed,ready,path,message}}
- GET /api/memes?q=&category=&sort=heat|name|frequency&data_mode=real|demo -> {items:Meme[],total,categories:string[],data_mode}
- GET /api/memes/{id}?data_mode= -> {meme:Meme,examples:Example[],relations:Link[]}
- GET /api/overview?data_mode= -> {data_mode,total_mentions,total_posts,total_comments,coverage_start,coverage_end,series:[{date,count}],platforms:[{name,count}],categories:[{name,count}],top:[{id,name,count}],methodology:string}
- GET /api/graph?data_mode= -> {nodes:Node[],links:Link[],data_mode,methodology:string}
- POST /api/analyze {text:string,context?:string,mode:auto|llm|rules} -> {engine:llm|rules,model:string|null,warning:string|null,overall_label:Label,summary:string,matches:Match[],request_id:string}
- GET /api/config -> {configured:boolean,base_url:string,model:string,has_key:boolean}; no secret returned.
- POST /api/config {base_url:string,model:string,api_key?:string} -> same shape; blank api_key preserves existing key.
- POST /api/import {platform:bili|wb|xhs|dy|ks|tieba|zhihu,content:string,format:json|jsonl|csv} -> {imported_posts,imported_comments,matched_records,skipped,warnings:string[]}; uploaded text only, no arbitrary filesystem path exposed.
- GET /api/crawler/status -> {installed,ready,path,message,jobs:Job[]}
- POST /api/crawler/start {platform:bili|wb|xhs|dy|ks|tieba|zhihu,keywords:string,max_notes:number} -> {job:Job}; server controls safe command and limits, only official checkout; no shell interpolation. Requires actual login. Start errors return HTTP 409/503 with detail. Jobs support GET /api/crawler/jobs/{id} and POST /api/crawler/jobs/{id}/stop. Job {id,status,platform,keywords,log:string[],message,import_result?}.

## Objects
Meme {id:string,name:string,aliases:string[],category:string,mechanism:string,period:string,original_meaning:string,current_meaning:string,risk_note:string,source_status:string,provenance:{file:string,sheet:string,row:number},stats:{mentions:number,posts:number,interactions:number,heat_score:number|null,trend_pct:number|null,series:[{date,count}],platforms:[{name,count}],data_mode:string,coverage_start:string|null,coverage_end:string|null}}
Node {id,name,category,value:number,heat_score:number|null,mentions:number,original_meaning,current_meaning}
Link {id,source,target,type,status:'accepted',source_sense,target_sense,claim,rationale,counterexample_or_limit,confidence,cross_review,evidence_ids,evidence_details,external_evidence,catalog_evidence,weight:1,weight_interpretation:'layout_only'}
- Current published relation types: duplicate_entry (12), near_meaning (5), construction_extension (1), evaluative_application (1), paired_quotation (1). No automatic shared_mechanism/cooccurrence/alias-intersection edges. Pending and downgraded records remain in the evidence artifact, not graph responses.
- Current graph includes review_meta and node literal_posts + compact review; real counts are frozen annual literal matches, not harmful-use counts. Demo/invalid/unpublished review must not expose real evidence or generate replacement edges.
- GET /api/semantic-review/{id}?data_mode=real|demo -> {review,review_meta}; GET /api/memes/{id} additionally returns those same review fields. Unknown ID is 404; missing/invalid overlay is explicitly unavailable, not a fabricated review.
- GET /api/annual?cohort=all|campaign -> fixed 2025-10-26–2026-10-25 Asia/Shanghai report; see [annual contract](<WEIBO_YEAR.md>). Its real-only cohort is independent of the general real/demo switch; comments/demo/out-of-window posts are excluded.
- Review identity is AI semantic reading, not human gold labels. Online LLM still consumes original catalog meanings; the overlay is not trained into or automatically injected into online inference.
Example {text,context,platform,published_at,url,kind:post|comment,data_mode}
Match {meme_id:string,term:string,start:number,end:number,label:Label,meaning:string,evidence:string[],reason:string}
Label normal = literal ordinary meaning; benign_meme = non-harmful meme/slang, including harmless jokes/self-deprecation; harmful = vulgar/degrading/attacking usage; uncertain = insufficient context. Labels refer to observable usage, not inferred real intent. Missing/API failure must never be disguised as successful model analysis. Rule mode is explicitly marked non-LLM demo and conservative.

## UI requirements
Chinese, cool-white and lead-gray research workspace with restrained ink-blue accents, compact navigation and controls, exactly 3 nav pages. Settings/data-crawler controls are dialogs or drawers, not a fourth main page. Visible real/demo switch; default real. Atlas 3D plus 2D fallback, meaningful relation legend, filtering and selected node sidebar. No automatic same-category or cooccurrence edges; only explicit accepted reviewed assertions, with sense/evidence/limit disclosure. Display dataset scope on graphs, not platform-wide heat claims. Responsive and accessible. Never expose API keys in browser bundles or console. Escape all imported text, no dangerouslySetInnerHTML. Source URLs must be http(s). Export user data locally via browser blob.
