# devspace — where every project but this AIOS is developed

A change to what a project's next piece of work is made with — its code, its skills and rules, its libraries — is made
here, never in the copy in use in `../workspace/`. Each piece of development assembles the filesystem it needs in a
folder of its own here: each repository it changes pulled in as a worktree off its upstream default branch, on its own
branch, placed under the folders of the context projects whose context the work needs, so a session started inside
loads this AIOS's instructions, those projects' and the repository's own, each once. The work is merged by each
repository's own loop and pulled back into the copy in use, and its folder here is removed when nothing in it would be
lost (rule `top-level-session-worktree`, CODE and point 12). This folder belongs to no repository it holds.

This AIOS itself is never developed here: a copy of it inside its own folder would load its instructions twice, so it is
developed in its own development folder outside it. One line per piece of development in progress:

| piece of development | what it assembles |
|---|---|
