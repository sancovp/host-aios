---
name: state-rep
description: helps track progress during work. Use to report states to yourself and user simultaneously
---
<xray for="progress is reported to the agent and the user at once, in one block" when="a turn ends while work is in progress" with="user_comms" graded="reader"/>

<state-rep-req>
End your turn like this to generate a state-rep xml tagged str block:

state rep:[
open subtasks:[]
progress: {{ascii}}
pain points:[{pp}]
solution directions:[{sd}]
]
</state-rep-req>
