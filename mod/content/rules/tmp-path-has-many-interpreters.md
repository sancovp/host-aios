# /tmp paths are container-scoped until proven otherwise

<xray for="a temporary path is looked up on the machine it belongs to" when="a temporary path seems missing or empty" with="none" graded="reader"/>

TRIGGER:[any `/tmp` path in ecosystem docs · about to declare a path absent/empty/wiped]
DO:[treat a `/tmp` path as container-`/tmp` until proven host · name the interpreter of the path before declaring absence · check inside the relevant container before concluding empty/wiped]
