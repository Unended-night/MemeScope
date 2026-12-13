# MemeScope implementation contract

Three pages: query (catalog and annotations), community map (navigation label: 图谱与研究), semantic analysis. React/TypeScript + FastAPI + SQLite. Source catalog is user's 150个梗.xlsx, do not invent historical provenance. All statistics distinguish real and demo; missing real stats are null, not fake zero heat. Harmful use means vulgar/degrading/attacking use, NOT every internet meme use. Labels: normal, benign_meme, harmful, uncertain.

## API (same-origin /api)
- GET /api/status -> {catalog_count, real_posts, real_comments, demo_posts, demo_comments, llm_configured, source_workbook, crawler:{installed,ready,path,message}}
- GET /api/memes?q=&category=&sort=heat|name|frequency&data_mode=real|demo -> {items:Meme[],total,categories:string[],data_mode}
- GET /api/memes/{id}?data_mode= -> {meme:Meme,examples:Example[],relations:Link[]}
- GET /api/overview?data_mode= -> {data_mode,total_mentions,total_posts,total_comments,coverage_start,coverage_end,series:[{date,count}],platforms:[{name,count}],categories:[{name,count}],top:[{id,name,count}],methodology:string}
- GET /api/memes?cards=true&include_overview=true -> compact cards, filtered total, categories, catalog_count and unfiltered overview from one snapshot. Each compact card and detail `meme` includes `graph_id` (the canonical community node ID, or null if unavailable). `total` counts definitions; the UI groups matching names and applies featured order locally.
- `overview.total_mentions` counts distinct (record, start, end) spans. `series` uses the same spans with a usable publication date in Shanghai; the ranking uses the same alias groups as individual cards.
- GET /api/community-graph -> {nodes,edges,panels,records}
- GET /api/research -> independent research tables and time series. This endpoint remains available separately; the atlas does not load or display these charts.
- GET /api/annotations -> aggregate counts and top queries
- POST /api/analyze {text:string,context?:string,mode:auto|llm|rules} -> {engine:llm|rules,model:string|null,warning:string|null,overall_label:Label,summary:string,matches:Match[],request_id:string}
- GET /api/config -> {configured:boolean,base_url:string,model:string,has_key:boolean}; no secret returned.
- POST /api/analyze/compare -> rules, sentence-only model and contextual model results, each with elapsed time and status.
- POST /api/config/test -> test the supplied configuration without saving it.
- POST /api/config {base_url:string,model:string,api_key?:string} -> same shape; a stored key may be reused only for the unchanged service address.
- POST /api/import {platform:bili|wb|xhs|dy|ks|tieba|zhihu,content:string,format:json|jsonl|csv} -> {imported_posts,imported_comments,matched_records,skipped,warnings:string[]}; uploaded text only, no arbitrary filesystem path exposed.
- GET /api/crawler/status -> {installed,ready,path,message,jobs:Job[]}
- POST /api/crawler/start {platform:bili|wb|xhs|dy|ks|tieba|zhihu,keywords:string,max_notes:number} -> {job:Job}; server controls safe command and limits, only official checkout; no shell interpolation. Requires actual login. Start errors return HTTP 409/503 with detail. Jobs support GET /api/crawler/jobs/{id} and POST /api/crawler/jobs/{id}/stop. Job {id,status,platform,keywords,log:string[],message,import_result?}.

## Objects
Meme {id:string,name:string,aliases:string[],category:string,mechanism:string,period:string,original_meaning:string,current_meaning:string,risk_note:string,source_status:string,provenance:{file:string,sheet:string,row:number},stats:{mentions:number,posts:number,interactions:number,heat_score:number|null,trend_pct:number|null,series:[{date,count}],platforms:[{name,count}],data_mode:string,coverage_start:string|null,coverage_end:string|null}}
Link {id,source,target,type,status:'accepted',source_sense,target_sense,claim,rationale,counterexample_or_limit,confidence,cross_review,evidence_ids,evidence_details,external_evidence,catalog_evidence}
- Dictionary details include accepted reviewed relations only. Demo/invalid/unpublished review must not expose real evidence or generate replacement edges.
- GET /api/semantic-review/{id}?data_mode=real|demo -> {review,review_meta}; GET /api/memes/{id} additionally returns those same review fields. Unknown ID is 404; missing/invalid overlay is explicitly unavailable, not a fabricated review.
- GET /api/annual?cohort=all|campaign -> fixed 2025-10-26–2026-10-25 Asia/Shanghai report; see [annual contract](<WEIBO_YEAR.md>). Its real-only cohort is independent of the general real/demo switch; comments/demo/out-of-window posts are excluded.
- Review identity is AI semantic reading, not human gold labels. Online LLM still consumes original catalog meanings; the overlay is not trained into or automatically injected into online inference.
Example {text,context,platform,published_at,url,kind:post|comment,data_mode}
Match {meme_id:string,term:string,start:number,end:number,label:Label,meaning:string,evidence:string[],reason:string}
Label normal = literal ordinary meaning; benign_meme = non-harmful meme/slang, including harmless jokes/self-deprecation; harmful = vulgar/degrading/attacking usage; uncertain = insufficient context. Labels refer to observable usage, not inferred real intent. Missing/API failure must never be disguised as successful model analysis. Rule mode is explicitly marked non-LLM demo and conservative.

## UI requirements
Chinese, cool-white and lead-gray research workspace with restrained ink-blue accents, compact navigation and controls, exactly 3 nav pages. Model settings open in a dialog. The atlas retains the source community layout and four edge types, with filters and a selected-node sidebar. The graph page requests only `/api/community-graph` and displays direct relationships in the node sidebar. Responsive and accessible. Never expose API keys in browser bundles or console. Escape all imported text, no dangerouslySetInnerHTML. Source URLs must be http(s). Export user data locally via browser blob.
