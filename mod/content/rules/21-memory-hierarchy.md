# Three-tier memory

<xray for="each thing learned goes to the store that fits how long it lasts" when="something was learned, or a task ends" with="the-host-aios-scratchpad · 00-meta" graded="test note"/>

TRIGGER:[something learned and about to be written down (⇒ which tier owns it?) · about to promote a scratchpad insight into a rule · a task finishing (⇒ wipe the transient tier)]
TIERS:[
1. Semantic-graph (Mind Palace / Carton / Neo4j) = relational knowledge about codebase/concepts — use continuously during research
2. Transient session = the scratchpads — every project's own (`<project>/.claude/rules/<project>_scratchpad.md`, a rule committed like every rule, injected wherever that project is worked) holding its notes of UNDONE work, each a command with the moment it fires and never a state (a state is a row of a board) — a project whose folder publishes keeps them in a holding file: in its own `workspace/` once its publisher leaves that folder out, beside its folder until then (`how-to-save-work`) — and [[the-host-aios-scratchpad]], the top, holding only the refs to the project scratchpads with open work — the ONLY places notes go; each window rolls its own current task up before its next, done work removed (the shape and the law: the top scratchpad's instructions)
3. Regulatory long-term (the AIOS's rules — written in a new release where [[user_info]] binds THE AIOS RELEASES, else `~/.claude/rules/` — or `<project>/.claude/rules/`) = permanent operational rules
]
DO:[promote a scratchpad insight to a rule ONLY after it worked 2-3× · is general · has a clear trigger+success · send the history of a change (what changed, what it replaced, why) to no tier: append it to the project's `CHANGELOG.md`, which is never injected]
NOT:[promote one-offs · keep a change's history in a scratchpad or a rule]
