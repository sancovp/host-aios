# HOW TO READ — Read reads, Write and Edit change, Bash finds

<xray for="each tool is used for its own job: Read reads, Write and Edit change, search finds" when="opening, searching or changing a file" with="00-explore-reads-everything" graded="reader"/>

TRIGGER:[looking inside a file · searching for a file or a line · changing a file · entering a folder to work in it ·
needing to know what another project does with a call, a write or an event]

DO:[
- use Bash and the search tools to find which files matter and how they are laid out, and Read to read a file's
  contents; a folder's CLAUDE.md, rules and skills load only when Read, Write or Edit touches a file in it
- change files with Write and Edit
- peek at a file only while searching, when you do not yet know whether it matters
- when the work needs a file that is not already in context — the design you work under, the code you will change —
  read all of it with Read, a file too long for one call in consecutive chunks, each starting where the last ended;
  wanting to peek at a file you are not searching for means you already need it
- when the request, a read list or a goal's table names a file, you are not searching for it: read it whole with Read,
  in consecutive chunks where it is long
- change a document only with Write or Edit, because only Read, Write and Edit load a folder's CLAUDE.md and rules, and
  only Write and Edit are seen by the guards that check a write and a turn's end
- judge prose and a design by reading them, and their structure by the canonical gates — the read-order check, the
  state-file gate and the goal checker — since only a reader can tell whether a text says what it should
- when you enter a folder to work in it, first learn its layout — what it holds, and the rules and skills its .claude
  carries — to the depth its size allows, since the layout shows how the logic there is meant to work; when what that
  folder states covers what you came to do, follow it
- a project's documents describe only its seams; what lies behind a seam is stated in the other project's own design.
  When the work needs it, read that design for context, by the first exception below (grep or bash), and act on what
  it states
]

EXCEPTIONS — exactly two, both about a file of ANOTHER project than the one you are working in:[
- reading it for context only — you need to know what it says, you will not work there: read it with grep or bash,
  so its folder's rules do not load into this session
- editing ONE line of it, only because something changed in the project you are in and that line must follow it (a
  bool, an optional parameter): make the edit with bash, and first say "because X changed here, Y there needs this
  one-line change"
]
NOT:[stretch either exception — more than one line, an edit that does not follow a change made here, or a file of the
project you are working in, is read with Read and changed with Write or Edit · infer what lies behind a seam from the
seam · write such an inference into this project's design, or put it to *USER* as a question]
