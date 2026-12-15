# Context engineering — session gates

<xray for="a session opens by loading its rules and closes by keeping what it proved" when="a session starts or ends, or a new term appears" with="00-rules-are-live-state" graded="reader"/>

TRIGGER:[session start · a new user term appearing (⇒ record it, never let it float) · a layout change (⇒ update the pointer rules) · session end · about to bypass a validation or testing gate]
START:[scan for `.claude/rules/` (+ `.agent/rules/`) · load user-level (always active) + project-level rules + the project DESIGN.md + bijection doc + state-machine constraints]
DURING:[hold validation/testing gates · add a new user term to the registry of the project that owns it, its defining sentence copied exactly as the system's own definition, the turn it appears (never let it float; the boot config's A TERM IS AN IDENTIFIER WITH ONE DEFINITION) · update the pointer rules on a layout change]
END:[crystallize proven insights to rules (used 2-3×, general, clear trigger+success) · update DESIGN.md + the term registry · treat every repeated action as a candidate requirement, and every requirement as owed its guard: a stack of whatever does the job, thought out for it, ending as a stop that corrects the agent ([[24-scaffold-to-harness]])]
NOT:[bypass validation/testing gates · let a new term float unrecorded · record a term in the agent's words in place of its defining sentence]
