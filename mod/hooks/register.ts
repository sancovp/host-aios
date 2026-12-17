import type { Register } from 'claude-code'

// prompt-mirror — what Claude Code sends the model, mirrored into one YAML file per session, and changed by one
// control file the mod only reads. The design: ../../DESIGN.md.

// ─── YAML: the subset this mod writes (maps, lists, scalars, block text) and reads (maps, scalars, block text) ───

export type Tree = { [key: string]: string | Tree }

const SAFE_KEY = /^[A-Za-z0-9_-]+$/

function key(k: string): string {
  return SAFE_KEY.test(k) ? k : JSON.stringify(k)
}

function scalar(v: unknown): string {
  if (v === null || v === undefined) return 'null'
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  return JSON.stringify(String(v))
}

// a block of text at `indent`: `|` keeps the final newline, `|-` has none; an indentation indicator when the first
// line starts with a space, so a reader does not take that space for the block's own indentation
function block(text: string, indent: number): string[] {
  const endsNewline = text.endsWith('\n')
  const body = endsNewline ? text.slice(0, -1) : text
  const lines = body.split('\n')
  const first = lines.find(l => l.trim() !== '') ?? ''
  const header = '|' + (/^\s/.test(first) ? '2' : '') + (endsNewline ? '' : '-')
  const pad = ' '.repeat(indent)
  return [header, ...lines.map(l => (l === '' ? '' : pad + l))]
}

function isMultiline(v: unknown): v is string {
  return typeof v === 'string' && (v.includes('\n') || v.length > 120)
}

function emitMap(obj: Record<string, unknown>, indent: number): string[] {
  const pad = ' '.repeat(indent)
  const out: string[] = []
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined) continue
    if (isMultiline(v)) {
      const [header, ...rest] = block(v, indent + 2)
      out.push(pad + key(k) + ': ' + header, ...rest)
    } else if (Array.isArray(v)) {
      if (v.length === 0) out.push(pad + key(k) + ': []')
      else {
        out.push(pad + key(k) + ':')
        for (const item of v) out.push(...emitItem(item, indent + 2))
      }
    } else if (v !== null && typeof v === 'object') {
      const entries = Object.keys(v as object)
      if (entries.length === 0) out.push(pad + key(k) + ': {}')
      else out.push(pad + key(k) + ':', ...emitMap(v as Record<string, unknown>, indent + 2))
    } else out.push(pad + key(k) + ': ' + scalar(v))
  }
  return out
}

function emitItem(item: unknown, indent: number): string[] {
  const pad = ' '.repeat(indent)
  if (item !== null && typeof item === 'object' && !Array.isArray(item)) {
    const lines = emitMap(item as Record<string, unknown>, indent + 2)
    if (lines.length === 0) return [pad + '- {}']
    lines[0] = pad + '- ' + (lines[0] ?? '').slice(indent + 2)
    return lines
  }
  if (isMultiline(item)) {
    const [header, ...rest] = block(item, indent + 2)
    return [pad + '- ' + header, ...rest]
  }
  return [pad + '- ' + scalar(item)]
}

export function toYaml(obj: Record<string, unknown>): string {
  return emitMap(obj, 0).join('\n') + '\n'
}

const KEY_LINE = /^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s:#'"][^:]*?)\s*:(?:\s+(.*))?$/

function unquoteKey(k: string): string {
  if (k.startsWith('"')) return JSON.parse(k)
  if (k.startsWith("'")) return k.slice(1, -1).replace(/''/g, "'")
  return k
}

function plainValue(rest: string, line: number): string {
  const dq = rest.match(/^("(?:[^"\\]|\\.)*")\s*(?:#.*)?$/)
  if (dq) return JSON.parse(dq[1] ?? '""')
  const sq = rest.match(/^'((?:[^']|'')*)'\s*(?:#.*)?$/)
  if (sq) return (sq[1] ?? '').replace(/''/g, "'")
  if (rest.startsWith('"') || rest.startsWith("'")) throw new Error('line ' + line + ': an unclosed quote')
  return rest.replace(/\s+#.*$/, '').trim()
}

// maps, scalars and block text — what a control file needs; anything else is refused with its line number
export function parseYaml(text: string): Tree {
  const lines = text.replace(/\r\n?/g, '\n').split('\n')
  const root: Tree = {}
  const stack: { indent: number; node: Tree }[] = [{ indent: -1, node: root }]
  let i = 0
  while (i < lines.length) {
    const raw = lines[i] ?? ''
    const trimmed = raw.trimStart()
    if (trimmed === '' || trimmed.startsWith('#')) {
      i++
      continue
    }
    const lead = raw.slice(0, raw.length - trimmed.length)
    if (lead.includes('\t')) throw new Error('line ' + (i + 1) + ': a tab in the indentation')
    const indent = lead.length
    const m = trimmed.match(KEY_LINE)
    if (!m) throw new Error('line ' + (i + 1) + ': expected "key: value", got ' + JSON.stringify(trimmed.slice(0, 60)))
    const k = unquoteKey(m[1] ?? '')
    const rest = (m[2] ?? '').trim()
    const top = (): { indent: number; node: Tree } => stack[stack.length - 1] ?? stack[0] ?? { indent: -1, node: root }
    while (stack.length > 1 && top().indent >= indent) stack.pop()
    const parent = top().node
    if (rest === '' || rest.startsWith('#')) {
      const child: Tree = {}
      parent[k] = child
      stack.push({ indent, node: child })
      i++
      continue
    }
    const b = rest.match(/^\|([+-]?)([1-9]?)([+-]?)\s*(?:#.*)?$/)
    if (b) {
      const chomp = b[1] || b[3]
      let content = b[2] ? indent + Number(b[2]) : -1
      i++
      const body: string[] = []
      while (i < lines.length) {
        const l = lines[i] ?? ''
        if (l.trim() === '') {
          body.push('')
          i++
          continue
        }
        const li = l.length - l.trimStart().length
        if (content === -1) {
          if (li <= indent) break
          content = li
        }
        if (li < content) break
        body.push(l.slice(content))
        i++
      }
      const trailing: string[] = []
      while (body.length > 0 && body[body.length - 1] === '') trailing.push(body.pop() as string)
      let value = body.join('\n')
      if (chomp === '+') value += '\n' + trailing.map(() => '\n').join('')
      else if (chomp !== '-' && body.length > 0) value += '\n'
      parent[k] = value
      continue
    }
    parent[k] = plainValue(rest, i + 1)
    i++
  }
  return root
}

// ─── THE CONTROL FILE: what to change in what is sent ───

export const DROP = 'drop'

export type Control = {
  system: Record<string, string>
  systemAppend?: string
  context: Record<string, string>
  attachments: Record<string, string>
  compactInstructions?: string
  compactAppend?: string
  compactRemove: Record<string, string> // a name → a sentence cut out of the rows a compaction stores
}

function textMap(tree: Tree, name: string, label: string = name): Record<string, string> {
  const node = tree[name]
  if (node === undefined) return {}
  if (typeof node === 'string') throw new Error('"' + label + '" must hold keys, one per thing to change')
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(node)) {
    if (typeof v !== 'string') throw new Error('"' + label + '.' + k + '" must be text or drop')
    out[k] = v
  }
  return out
}

export function readControl(text: string): Control {
  const tree = parseYaml(text)
  const system = textMap(tree, 'system')
  const systemAppend = system['append']
  delete system['append']
  const compactNode = tree['compact']
  let compact: Tree = {}
  if (compactNode !== undefined) {
    if (typeof compactNode === 'string') throw new Error('"compact" must hold keys: instructions, append, remove')
    compact = compactNode
  }
  for (const [k, v] of Object.entries(compact)) {
    if (k === 'remove') continue
    if (k !== 'instructions' && k !== 'append') throw new Error('"compact.' + k + '" is not a key: instructions, append, remove')
    if (typeof v !== 'string') throw new Error('"compact.' + k + '" must be text')
  }
  return {
    system,
    systemAppend,
    context: textMap(tree, 'context'),
    attachments: textMap(tree, 'attachments'),
    compactInstructions: compact['instructions'] as string | undefined,
    compactAppend: compact['append'] as string | undefined,
    compactRemove: textMap(compact, 'remove', 'compact.remove'),
  }
}

export function countOverrides(c: Control): number {
  return (
    Object.keys(c.system).length +
    Object.keys(c.context).length +
    Object.keys(c.attachments).length +
    Object.keys(c.compactRemove).length +
    (c.systemAppend ? 1 : 0) +
    (c.compactInstructions !== undefined ? 1 : 0) +
    (c.compactAppend ? 1 : 0)
  )
}

// each named sentence cut out wherever it stands, its whitespace matched loosely (a line break where the file has a
// space still matches); what is left is closed up so no blank run remains where it stood
export function removeAll(text: string, removals: Record<string, string>): { text: string; removed: string[] } {
  const removed: string[] = []
  let out = text
  for (const [name, sentence] of Object.entries(removals)) {
    const words = sentence.trim()
    if (words === '') continue
    const pattern = new RegExp(words.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+'), 'g')
    const next = out.replace(pattern, '')
    if (next !== out) {
      removed.push(name)
      out = next
    }
  }
  if (removed.length > 0) out = out.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n')
  return { text: out, removed }
}

const EMPTY: Control = { system: {}, context: {}, attachments: {}, compactRemove: {} }

export const TEMPLATE = `# prompt-mirror — THE CONTROL FILE. The mod reads it and never writes it; edit it while a session runs and the
# next request carries the change. What Claude Code sends, as it would send it, is in mirror.yaml beside this file.
#
# A value is text (a block: \`key: |\` then the text, indented) that replaces what is sent, or the word drop, which
# leaves it out. Keys come from mirror.yaml.
#
# system:                       # the system prompt, by section id
#   tone: drop
#   append: |                   # a section of your own, added last
#     ...
# context:                      # the first message's blocks: claudeMd (CLAUDE.md + the rules), userEmail, currentDate
#   currentDate: drop
# attachments:                  # each injected message, by its key in mirror.yaml
#   todo_reminder: drop
#   "hook:SessionStart": |      # a settings hook's injected text, by the hook's event
#     ...
# compact:                      # the compaction
#   instructions: |             # replaces what its summarizer is told (the /compact text included)
#     ...
#   append: |                   # added after what it is told
#     ...
#   remove:                     # sentences cut out of what it stores (the summary Claude Code injects), each named
#     a_name: |
#       the sentence, word for word as mirror.yaml shows it
`

// ─── THE ONE COPY: every instruction text in the context once, compared by its text, never by its path ───
// An instruction text is a CLAUDE.md or a rule. It can reach the model by four ways: the first message's context, a
// folder's files Claude Code loads as the work enters it (`nested_memory`), the files the write step hands over, and the
// system prompt. Each agent has a ledger of the texts its context holds; a text that arrives again is left out, whatever
// path it came by, and what a compaction removes leaves the ledger with it.

// what two copies of one text have in common: no frontmatter, no HTML comment, any run of whitespace one space
export function bodyOf(text: string): string {
  return withoutFrontmatter(text).replace(/<!--[\s\S]*?-->/g, '').replace(/\s+/g, ' ').trim()
}

function withoutFrontmatter(text: string): string {
  return text.replace(/^\uFEFF?---\r?\n[\s\S]*?\r?\n---[ \t]*(\r?\n|$)/, '')
}

const HEADER = /^(?:tool\.call hook additional context: )?Contents of (\/[^\n]+?)(?: \([^\n]*\))?:\n\n/gm

// a message of instruction files cut into its files, each with the path it names and its own text as sent
export function instructionParts(text: string): { path: string; text: string; raw: string }[] {
  const at = [...text.matchAll(HEADER)]
  return at.map((m, i) => {
    const from = m.index as number
    const raw = text.slice(from, i + 1 < at.length ? (at[i + 1]?.index as number) : text.length)
    return { path: m[1] ?? '', text: raw.slice(m[0].length), raw }
  })
}

type Held = { path: string; via: 'context' | 'nested' | 'handed' }
const ledgers = new Map<string, Map<string, Held>>() // an agent's id ('' the main session) → text → where it came from
const leftOut = new Map<string, { path: string; same_as: string; agent?: string; characters: number; times: number }>()
const systemSent = new Map<string, string>() // each system prompt shape → its text as sent
const systemFiles = new Map<string, Set<string>>() // each system prompt shape → the instruction texts the system step put in it

function ledgerOf(agent: string): Map<string, Held> {
  let l = ledgers.get(agent)
  if (!l) ledgers.set(agent, (l = new Map()))
  return l
}

// a text every system prompt seen so far carries is in the main session's context; a helper agent runs on a system
// prompt of its own, which this mod is never asked about, so nothing is taken for held by it on that ground
function inSystem(body: string): boolean {
  return systemSent.size > 0 && [...systemSent].every(([shape, t]) => systemFiles.get(shape)?.has(body) || t.includes(body))
}

function holderOf(agent: string, body: string): string | null {
  if (body === '') return null
  return ledgerOf(agent).get(body)?.path ?? (agent === '' && inSystem(body) ? 'the system prompt' : null)
}

function noteLeftOut(agent: string, path: string, sameAs: string, characters: number): void {
  const k = agent + ' ' + path
  const prior = leftOut.get(k)
  leftOut.set(k, { path, same_as: sameAs, agent: agent || undefined, characters, times: (prior?.times ?? 0) + 1 })
}

// What an agent was given in its own conversation: the instruction texts a context message brought it, and the skills
// listed to it, each by its text. Claude Code sends every instruction file again when one of them changes, and lists a
// skill once for each folder or plugin that carries it, so both are cut to what the agent was not given yet.
const given = new Map<string, Map<string, string>>() // agent → instruction text → its path
const listed = new Map<string, Map<string, string>>() // agent → skill description → the name it is listed under
const answers = new Map<string, Map<string, string | null>>() // agent → a message as Claude Code made it → what was sent

function mapOf<V>(all: Map<string, Map<string, V>>, agent: string): Map<string, V> {
  let m = all.get(agent)
  if (!m) all.set(agent, (m = new Map()))
  return m
}

// a message of instruction files without the files the agent holds; null when it holds them all
function onlyNewInstructions(agent: string, text: string): string | null {
  const parts = instructionParts(text)
  if (!parts.length) return text
  const have = mapOf(given, agent)
  const keep = parts.filter(p => {
    const body = bodyOf(p.text)
    if (body === '') return true
    const entry = ledgerOf(agent).get(body)
    // a text the first message is planned to hold is in the ledger before that message brings it
    const holder = have.get(body) ?? (entry && entry.via !== 'context' ? entry.path : undefined) ?? (agent === '' && inSystem(body) ? 'the system prompt' : undefined)
    if (holder !== undefined) {
      noteLeftOut(agent, p.path, holder, p.text.length)
      return false
    }
    have.set(body, p.path)
    if (!entry) ledgerOf(agent).set(body, { path: p.path, via: 'context' })
    return true
  })
  if (keep.length === parts.length) return text
  return keep.length ? text.slice(0, text.indexOf(parts[0]?.raw ?? '')) + keep.map(p => p.raw).join('') : null
}

const SKILL = /^- ([^\s:]+(?::[^\s:]+)*(?: \([^)\n]*\))?): /gm

// a skill listing cut into its entries; what stands between two recognised names belongs to the first, so an entry is
// equal to another only when all of it is
export function skillEntries(text: string): { name: string; body: string; raw: string }[] {
  const at = [...text.matchAll(SKILL)]
  return at.map((m, i) => {
    const raw = text.slice(m.index as number, i + 1 < at.length ? (at[i + 1]?.index as number) : text.length)
    return { name: m[1] ?? '', body: raw.slice(m[0].length).replace(/\s+/g, ' ').trim(), raw }
  })
}

// a listing with each skill once: within it, a plugin's name is kept before a folder's bare one; a skill listed to the
// agent before is left out, and its new name is given on one line, since it may be the only one that can be called
function onlyNewSkills(agent: string, text: string): string | null {
  const entries = skillEntries(text)
  if (!entries.length) return text
  const have = mapOf(listed, agent)
  const best = new Map<string, string>()
  for (const s of entries) {
    const b = best.get(s.body)
    if (s.body !== '' && (b === undefined || (!b.includes(':') && s.name.includes(':')))) best.set(s.body, s.name)
  }
  const again: string[] = []
  const keep = entries.filter(s => {
    if (s.body === '') return true
    const before = have.get(s.body)
    if (before === undefined && best.get(s.body) === s.name) return true
    noteLeftOut(agent, 'skill ' + s.name, 'skill ' + (before ?? best.get(s.body)), s.raw.length)
    if (before !== undefined && before !== s.name) again.push(s.name)
    return false
  })
  keep.forEach(s => s.body !== '' && have.set(s.body, s.name))
  if (keep.length === entries.length) return text
  const kept = keep.length ? text.slice(0, text.indexOf(entries[0]?.raw ?? '')) + keep.map(s => s.raw).join('') : ''
  const names = again.length ? 'These skills, described in an earlier listing, can also be called by these names: ' + again.join(', ') : ''
  return [kept.trimEnd(), names].filter(Boolean).join('\n\n') || null
}

// Claude Code asks again about messages it already stored (a resume, a reload of this mod); each keeps its first answer
function onceFor(agent: string, text: string, cut: (agent: string, text: string) => string | null): string | null {
  const known = mapOf(answers, agent)
  if (!known.has(text)) known.set(text, cut(agent, text))
  return known.get(text) as string | null
}

// THE STORED CONVERSATION — a mod loaded into a running or resumed session is asked again about the messages it already
// carries. They are cached as they were sent, and a changed one makes everything after it be read again at full price. So
// what the conversation holds is read once, before the first answer: its messages are answered as they stand, and
// their instruction files and skills count as held, so only what arrives after them is cut.
const stored = new Map<string, string>() // agent → the injected messages its conversation holds, whitespace squashed
const reading = new Map<string, Promise<void>>()

function squash(text: string): string {
  return text.replace(/\s+/g, ' ').trim()
}

function isStored(agent: string, text: string): boolean {
  const t = squash(text)
  return t !== '' && (stored.get(agent) ?? '').includes(t)
}

export function readStored(agent: string, messages: readonly any[]): void {
  const all: string[] = []
  for (const m of messages) {
    if (m?.role !== 'user') continue
    const blocks = typeof m.content === 'string' ? [{ type: 'text', text: m.content }] : m.content ?? []
    for (const b of blocks) {
      if (b?.type !== 'text' || !String(b.text).includes('<system-reminder>')) continue
      for (const one of String(b.text).split('<system-reminder>').slice(1)) {
        const text = one.replace(/<\/system-reminder>[\s\S]*$/, '')
        all.push(squash(text))
        for (const p of instructionParts(text)) {
          const body = bodyOf(p.text)
          if (body === '') continue
          if (!mapOf(given, agent).has(body)) mapOf(given, agent).set(body, p.path)
          const was = ledgerOf(agent).get(body)
          if (!was || was.via === 'context') ledgerOf(agent).set(body, { path: p.path, via: 'nested' })
        }
        for (const s of skillEntries(text)) if (s.body !== '' && !mapOf(listed, agent).has(s.body)) mapOf(listed, agent).set(s.body, s.name)
      }
    }
  }
  stored.set(agent, all.join('\n'))
}

function storedRead($: any, agent: string): Promise<void> {
  let p = reading.get(agent)
  if (!p) {
    p = (async () => {
      try {
        const got: any = await $.session.messages(agent ? { agentId: agent, as: 'api' } : { as: 'api' })
        readStored(agent, Array.isArray(got) ? got : got?.messages ?? [])
      } catch {
        // a conversation that cannot be read is taken for a new one
      }
    })()
    reading.set(agent, p)
  }
  return p
}

let ledgerSession = ''

// a new conversation (a start, a resume, /clear) holds nothing yet
async function enterSession($: any): Promise<void> {
  const id = String(await $.session.id())
  if (id === ledgerSession) return
  for (const m of [ledgers, held, given, listed, answers, stored, reading]) m.clear()
  ledgerSession = id
}

// a compaction takes away what the conversation carried; the first message's context is sent again after it
function forgetConversation(agent: string): void {
  for (const m of [given, listed, answers]) m.delete(agent)
  const l = ledgerOf(agent)
  for (const [body, h] of [...l]) if (agent !== '' || h.via !== 'context') l.delete(body)
  held.delete(agent)
}

// ─── THE CONTENT STEP: the host AIOS's boot config and rules, in every session that lacks them ───
// They come from the installed AIOS folder, the one the global home's pointer line names, so the copy a session reads is
// the one its user filled out; where no pointer line is loaded, from this mod's own `content/` folder, which the host
// AIOS's build writes (`CLAUDE.md`, `rules/<rule>`, `manifest.json`). Only a file whose text the session does not hold is
// added. With neither, as in prompt-mirror's own copy, nothing is added.

export type File = { path: string; content: string; [k: string]: unknown }
export type Carried = { path: string; text: string }

const POINTER = /^BEFORE ANYTHING ELSE, ALWAYS READ (\/.+)\/CLAUDE\.md WITH READ\(\)$/

export function pointedFolder(files: readonly File[]): string | null {
  for (const f of files) {
    const m = POINTER.exec(String(f.content ?? '').trim())
    if (m?.[1]) return m[1]
  }
  return null
}

// the files the first message carries: each text once, then every carried file whose text the session lacks. Only the
// text decides: a rule of the host AIOS's level can be the template of a rule an AIOS fills out under the same name, and
// both are sent.
export function planFiles(loaded: readonly File[], carried: readonly Carried[], inSystemPrompt: (body: string) => boolean = () => false) {
  const files: File[] = []
  const out: { path: string; same_as: string; characters: number }[] = []
  const seen = new Map<string, string>()
  for (const f of loaded) {
    const body = bodyOf(String(f.content ?? ''))
    const same = body === '' ? undefined : seen.get(body) ?? (inSystemPrompt(body) ? 'the system prompt' : undefined)
    if (same !== undefined) {
      out.push({ path: f.path, same_as: same, characters: String(f.content).length })
      continue
    }
    seen.set(body, f.path)
    files.push(f)
  }
  const added: File[] = []
  for (const c of carried) {
    const body = bodyOf(c.text)
    if (body === '' || seen.has(body) || inSystemPrompt(body)) continue
    seen.set(body, c.path)
    added.push({ path: c.path, kind: 'project', content: withoutFrontmatter(c.text) })
  }
  // the boot config is here, so the line ordering it read would bring a second copy of it
  const boot = carried.find(c => base(c.path) === 'CLAUDE.md')
  const bootBody = boot ? bodyOf(boot.text) : ''
  const where = boot && inSystemPrompt(bootBody) ? 'the system prompt' : 'these instructions'
  const all = [...files, ...added].map(f =>
    boot && (seen.has(bootBody) || inSystemPrompt(bootBody)) && POINTER.test(String(f.content ?? '').trim())
      ? { ...f, content: 'The host AIOS\'s boot config, ' + boot.path + ', and its rules are already in ' + where + '. Do not read that file to load them.' }
      : f,
  )
  return { files: all, added, leftOut: out }
}

export function renderFiles(files: readonly File[]): string {
  return files.map(f => 'Contents of ' + f.path + ':\n\n' + f.content).join('\n\n')
}

// the blocks with files added to their text: for a session whose files another plugin's rewrite made unknown
export function addContent(blocks: readonly { name: string; text: string }[], files: readonly File[]): { name: string; text: string }[] {
  if (!files.length) return [...blocks]
  const text = renderFiles(files)
  const at = blocks.findIndex(b => b.name === 'claudeMd')
  if (at === -1) return [{ name: 'claudeMd', text }, ...blocks]
  return blocks.map((b, i) => (i === at ? { ...b, text: (b.text ? b.text + '\n\n' : '') + text } : b))
}

let content: Carried[] | undefined = undefined // this copy's own content/ folder, read once; empty when it has none

async function ownContent($: any): Promise<Carried[]> {
  if (content !== undefined) return content
  try {
    const root = String($.plugin.root ?? '').replace(/\/+$/, '') + '/content'
    const manifest = JSON.parse(await $.fs.read(root + '/manifest.json'))
    const found: Carried[] = [{ path: root + '/CLAUDE.md', text: await $.fs.read(root + '/CLAUDE.md') }]
    for (const name of manifest.rules ?? []) found.push({ path: root + '/rules/' + name, text: await $.fs.read(root + '/rules/' + name) })
    content = found
  } catch {
    content = []
  }
  return content
}

async function installedContent($: any, folder: string): Promise<Carried[]> {
  try {
    const paths = [folder + '/CLAUDE.md']
    await listRules($, folder + '/.claude/rules', 0, paths)
    const excludes = await excludesOf($)
    const found: Carried[] = []
    for (const p of paths) if (!excludes.some(r => r.test(p))) found.push({ path: p, text: await $.fs.read(p) })
    return found
  } catch {
    return []
  }
}

async function carriedFor($: any, files: readonly File[]): Promise<Carried[]> {
  const own = await ownContent($)
  if (!own.length) return [] // prompt-mirror's own copy carries no AIOS
  const folder = pointedFolder(files)
  const installed = folder ? await installedContent($, folder) : []
  if (installed.length) return installed
  // a session started inside an installed folder already holds its filled-out copy of these files
  const boot = bodyOf(own[0]?.text ?? '')
  return files.some(f => bodyOf(String(f.content ?? '')) === boot) ? [] : own
}

// ─── THE SYSTEM STEP: the host AIOS's boot config and rules sent as a section of the system prompt ───
// Claude Code sends a person's instruction files in the first message, never in the system prompt. Where this copy
// carries the host AIOS (`content/`), its boot config and rules are added to the system prompt as one section, and the
// same texts are then left out of the first message and of every later sending, since the main session holds them. They
// are decided once for a conversation, from the instruction files the session itself loads and from nothing else, and
// read once, so the section's text never changes while it runs and the prompt cache stands. Claude Code renders the
// system prompt before it plans the first message, so the decision is made at that first render, from the engine's own
// list of the files in context; a conversation whose first system prompt went out without the section keeps its files
// in the first message, as Claude Code sends them, and gets no section at all: no file is ever in neither place. A
// helper agent's system prompt is its own, so helper agents keep receiving the files in their messages. The control
// file turns it off: `system.<SYSTEM_ID>: drop`.

export const SYSTEM_ID = 'host-aios:instructions'
// the sentence Claude Code itself puts before a person's instruction files in the first message, word for word, so the
// files carry the same standing here as there
const SYSTEM_INTRO = 'Codebase and user instructions are shown below. Be sure to adhere to these instructions. IMPORTANT: These instructions OVERRIDE any default behavior and you MUST follow them exactly as written.'

const systemSets = new Map<string, Carried[]>() // a conversation → the files its system prompt carries

function dirOf(p: string): string {
  return p.slice(0, p.lastIndexOf('/')) || '/'
}

// the files the system prompt carries, decided from the instruction files the session itself loads and from nothing
// else: the installed AIOS folder the loaded pointer line names; else the folder of a loaded boot config; else this
// copy's own `content/`
async function wholeSet($: any, loaded: readonly File[]): Promise<Carried[]> {
  const own = await ownContent($)
  if (!own.length) return []
  const boot = bodyOf(own[0]?.text ?? '')
  const inside = loaded.find(f => base(String(f.path)) === 'CLAUDE.md' && bodyOf(String(f.content ?? '')) === boot)
  const folder = pointedFolder(loaded) ?? (inside ? dirOf(String(inside.path)) : null)
  const installed = folder ? await installedContent($, folder) : []
  return installed.length ? installed : own
}

const sentBare = new Set<string>() // the conversations whose system prompt already went out with no section
let deciding = false

// the instruction files in the session's context now, as the engine lists them, each read from its path; null when the
// engine gives no list
async function loadedNow($: any): Promise<File[] | null> {
  if (deciding) return null
  deciding = true
  try {
    const usage: any = await $.session.usage({ breakdown: 'summary' })
    const listed = usage?.context?.breakdown?.memoryFiles
    if (!Array.isArray(listed)) return null
    const files: File[] = []
    for (const m of listed) {
      try {
        files.push({ path: String(m.path), content: await $.fs.read(String(m.path)) })
      } catch {
        // a listed file that cannot be read decides nothing
      }
    }
    return files
  } catch {
    return null
  } finally {
    deciding = false
  }
}

export function systemSection(set: readonly Carried[]): string {
  return SYSTEM_INTRO + '\n\n' + set.map(c => 'Contents of ' + c.path + ':\n\n' + withoutFrontmatter(c.text).trim()).join('\n\n')
}

// ─── THE WRITE STEP: a folder's instructions loaded when a shell command writes into it ───
// Claude Code loads a folder's CLAUDE.md and rules when Read, Write or Edit touches a file there, and only beneath the
// session's root. A file written by Bash — a redirect, tee, sed -i, cp, mv, or Python, Node or Perl code that opens a
// file for writing — loads nothing. This step finds the paths a command writes, and before the command runs hands the
// model every CLAUDE.md and rule of those folders, and of every folder above them, that the session does not hold yet.
// It also covers Read, Write and Edit outside the session's root, where Claude Code itself loads nothing.

export type Seg = { words: string[]; heredocs: string[]; redirects: string[] }

// the shell command cut into simple commands, quotes removed, each with its redirect targets and here-document bodies
export function shellParse(cmd: string): Seg[] {
  const segs: Seg[] = []
  let seg: Seg = { words: [], heredocs: [], redirects: [] }
  let word: string | null = null
  let redirectNext = false
  let skipNext = false
  const pending: { delim: string; seg: Seg }[] = []
  const endWord = () => {
    if (word === null) return
    if (skipNext) skipNext = false
    else if (redirectNext) {
      seg.redirects.push(word)
      redirectNext = false
    } else seg.words.push(word)
    word = null
  }
  const endSeg = () => {
    endWord()
    if (seg.words.length || seg.redirects.length || seg.heredocs.length) segs.push(seg)
    seg = { words: [], heredocs: [], redirects: [] }
  }
  let i = 0
  while (i < cmd.length) {
    const c = cmd[i]
    if (c === '\n') {
      endSeg()
      i++
      while (pending.length) {
        const { delim, seg: owner } = pending.shift()!
        const lines: string[] = []
        while (i < cmd.length) {
          const nl = cmd.indexOf('\n', i)
          const line = nl === -1 ? cmd.slice(i) : cmd.slice(i, nl)
          i = nl === -1 ? cmd.length : nl + 1
          if (line.replace(/^\t+/, '') === delim) break
          lines.push(line)
        }
        owner.heredocs.push(lines.join('\n'))
      }
      continue
    }
    if (c === ' ' || c === '\t') { endWord(); i++; continue }
    if (c === '#' && word === null) { while (i < cmd.length && cmd[i] !== '\n') i++; continue }
    if (c === "'") {
      const j = cmd.indexOf("'", i + 1)
      word = (word ?? '') + cmd.slice(i + 1, j === -1 ? cmd.length : j)
      i = j === -1 ? cmd.length : j + 1
      continue
    }
    if (c === '"') {
      let j = i + 1
      let s = ''
      while (j < cmd.length && cmd[j] !== '"') {
        if (cmd[j] === '\\' && j + 1 < cmd.length) { s += cmd[j + 1]; j += 2 } else s += cmd[j++]
      }
      word = (word ?? '') + s
      i = j + 1
      continue
    }
    if (c === '\\') { word = (word ?? '') + (cmd[i + 1] ?? ''); i += 2; continue }
    if (c === '$' && cmd[i + 1] === '(') { endSeg(); i += 2; continue }
    if (c === '`' || c === ';' || c === '|' || c === '&' || c === '(' || c === ')') {
      if (c === '&' && cmd[i + 1] === '>') { endWord(); redirectNext = true; i += cmd[i + 2] === '>' ? 3 : 2; continue }
      endSeg()
      i++
      continue
    }
    if (c === '<') {
      endWord()
      if (cmd.startsWith('<<<', i)) { skipNext = true; i += 3; continue }
      if (cmd.startsWith('<<', i)) {
        i += cmd[i + 2] === '-' ? 3 : 2
        while (cmd[i] === ' ') i++
        const m = /^(['"]?)([A-Za-z0-9_.-]+)\1/.exec(cmd.slice(i))
        if (m) { pending.push({ delim: m[2] ?? '', seg }); i += m[0].length }
        continue
      }
      skipNext = true
      i++
      continue
    }
    if (c === '>') {
      if (word !== null && /^\d$/.test(word)) word = null // the fd before the arrow: `2>`
      endWord()
      i += cmd[i + 1] === '>' || cmd[i + 1] === '|' ? 2 : 1
      while (cmd[i] === ' ') i++
      if (cmd[i] === '&') { i++; skipNext = true; continue } // `2>&1` names a descriptor, not a file
      redirectNext = true
      continue
    }
    word = (word ?? '') + c
    i++
  }
  endSeg()
  return segs
}

const INTERPRETERS = /^(python[0-9.]*|node|perl|ruby|deno|bun)$/
const SHELLS = /^(bash|sh|zsh|dash)$/
// a mode that writes is open()'s second argument or its mode=, never a letter of the path in its first
const WRITES_IN_CODE = /open\s*\([^,)]*,\s*(mode\s*=\s*)?['"][^'"]*[wax+][^'"]*['"]|mode\s*=\s*['"][^'"]*[wax+]|write_text|write_bytes|writeFile|appendFile|createWriteStream|\.write\s*\(|shutil\.(copy|move)|os\.(rename|replace|remove|unlink|makedirs)|\.touch\s*\(|\.unlink\s*\(|\.rename\s*\(|open\s*\(\s*my\s|print\s*\{/
const PATHLIKE = /^(~|\.{1,2})?\/?[\w.@+-]+(\/[\w.@+-]*)*$/

function base(p: string): string {
  const s = p.replace(/\/+$/, '')
  return s.slice(s.lastIndexOf('/') + 1)
}

export function resolvePath(dir: string, p: string, home: string): string {
  let s = p.startsWith('~/') || p === '~' ? home + p.slice(1) : p
  if (!s.startsWith('/')) s = dir.replace(/\/+$/, '') + '/' + s
  const out: string[] = []
  for (const part of s.split('/')) {
    if (part === '' || part === '.') continue
    if (part === '..') out.pop()
    else out.push(part)
  }
  return '/' + out.join('/')
}

// the string literals in a program's text that look like paths, when the text writes a file at all
// the code with every quoted text longer than a file mode emptied, so a write written inside a string — a test case, a
// message, code handed to another program as text — is never taken for a write the code makes; a mode ('w', 'a+') stays
export function unquoted(code: string): string {
  return code.replace(/("""|''')[\s\S]*?\1|(['"`])(?:\\.|(?!\2)[^\\\n])*\2/g, s => (s.length <= 5 ? s : "''"))
}

export function codeTargets(code: string): string[] | null {
  if (!WRITES_IN_CODE.test(unquoted(code))) return null
  const found: string[] = []
  for (const m of code.matchAll(/(['"])([^'"\n]{1,300})\1/g)) {
    const s = m[2] ?? ''
    if (s.includes('://') || !PATHLIKE.test(s)) continue
    if (s.includes('/') || /\.[A-Za-z0-9]{1,6}$/.test(s)) found.push(s)
  }
  return found
}

// dynamic: the command runs code that writes, so the paths it writes may be built as it runs (a glob, a walk, a list
// another program prints) and are found afterwards by what changed under `dirs`, the folders that code ran in ·
// guessed: the path literals of code that writes, which may as well be paths it only reads — used only where the
// listing of what changed cannot be made
export type Plan = { targets: string[]; guessed: string[]; scripts: { path: string; dir: string }[]; dynamic: boolean; dirs: string[] }

// every path a command writes, absolute; and the program files it runs, whose text is read for writes of their own
export function writeTargets(cmd: string, cwd: string, home: string, depth = 0): Plan {
  const plan: Plan = { targets: [], guessed: [], scripts: [], dynamic: false, dirs: [] }
  let dir = cwd
  const add = (p: string, at = dir) => {
    if (!p || p.startsWith('/dev/') || p.startsWith('-')) return
    plan.targets.push(resolvePath(at, p, home))
  }
  const fromCode = (code: string, at: string) => {
    const t = codeTargets(code)
    if (t === null) return
    plan.dynamic = true
    plan.dirs.push(at)
    if (t.length === 0) plan.guessed.push(resolvePath(at, '.', home) + '/.')
    t.forEach(p => plan.guessed.push(resolvePath(at, p, home)))
  }
  const merge = (inner: Plan) => {
    plan.targets.push(...inner.targets)
    plan.guessed.push(...inner.guessed)
    plan.scripts.push(...inner.scripts)
    plan.dirs.push(...inner.dirs)
    plan.dynamic = plan.dynamic || inner.dynamic
  }
  for (const seg of shellParse(cmd)) {
    seg.redirects.forEach(r => add(r))
    let w = seg.words.slice()
    while (w.length && /^[A-Za-z_][A-Za-z0-9_]*=/.test(w[0] ?? '')) w.shift()
    while (w.length && /^(sudo|command|env|time|nohup|exec|xargs|nice)$/.test(base(w[0] ?? ''))) w.shift()
    if (!w.length) continue // a here-document fed to no program is text, never code
    const name = base(w[0] ?? '')
    const args = w.slice(1)
    const plain = args.filter(a => a !== '' && !a.startsWith('-')) // '' is macOS sed's empty backup suffix
    if (name === 'cd') { dir = resolvePath(dir, args[0] ?? home, home); continue }
    if (name === 'tee' || name === 'touch' || name === 'truncate' || name === 'rm' || name === 'mkdir') plain.forEach(a => add(a))
    else if (name === 'cp' || name === 'mv' || name === 'install' || name === 'ln' || name === 'rsync') { if (plain.length >= 2) add(plain[plain.length - 1] ?? '') }
    else if (name === 'sed' || name === 'gsed') {
      if (args.some(a => /^-[a-zA-Z]*i/.test(a) || a.startsWith('--in-place'))) {
        const hasE = args.some(a => a === '-e' || a === '-f')
        const files = hasE ? plain.filter((a, k) => !['-e', '-f'].includes(args[args.indexOf(a) - 1] ?? '')) : plain.slice(1)
        files.forEach(a => add(a))
      }
    } else if (name === 'awk' || name === 'gawk') {
      if (args.join(' ').includes('inplace')) plain.slice(1).forEach(a => add(a))
    } else if (SHELLS.test(name)) {
      const k = args.indexOf('-c')
      if (depth < 3 && k !== -1 && args[k + 1]) merge(writeTargets(args[k + 1] ?? '', dir, home, depth + 1))
      if (depth < 3) seg.heredocs.forEach(h => merge(writeTargets(h, dir, home, depth + 1)))
      if (k === -1 && plain[0] && /\.(sh|bash|zsh)$/.test(plain[0])) plan.scripts.push({ path: resolvePath(dir, plain[0], home), dir })
    } else if (INTERPRETERS.test(name)) {
      const k = args.findIndex(a => a === '-c' || a === '-e' || a === '-E' || /^-[a-z]*e$/.test(a))
      if (k !== -1 && args[k + 1] !== undefined) {
        fromCode(args[k + 1] ?? '', dir)
        if (name === 'perl' && args.some(a => /^-[a-z]*i/.test(a))) args.slice(k + 2).filter(a => !a.startsWith('-')).forEach(a => add(a))
      }
      seg.heredocs.forEach(h => fromCode(h, dir))
      const script = plain.find(a => /\.(py|js|mjs|cjs|ts|pl|rb)$/.test(a))
      if (k === -1 && script) plan.scripts.push({ path: resolvePath(dir, script, home), dir })
    }
    // a here-document fed to any other program (cat, tee) is text it writes, never code it runs; its target is the
    // program's own redirect or argument, named above
  }
  plan.targets = [...new Set(plan.targets)]
  plan.guessed = [...new Set(plan.guessed)]
  plan.dirs = [...new Set(plan.dirs)]
  return plan
}

// the folders a written path's instructions come from: the folder it is written in (the path itself when it names a
// folder), and every folder above it
export function foldersOf(target: string): string[] {
  const start = target.endsWith('/.') ? target.slice(0, -2) : target.slice(0, target.lastIndexOf('/')) || '/'
  const out: string[] = []
  let d = start
  while (true) {
    out.push(d)
    if (d === '/' || d === '') break
    d = d.slice(0, d.lastIndexOf('/')) || '/'
  }
  return out
}

// what each agent already holds: the instruction files of the session's start, those Claude Code loaded since, and
// those this step handed it
const held = new Map<string, Set<string>>()

function heldBy(agent: string): Set<string> {
  let s = held.get(agent)
  if (!s) {
    s = new Set(contextFiles)
    held.set(agent, s)
  }
  return s
}

const RULES_DEPTH = 3
// what one result carries at most; Claude Code keeps only a head and a path of what passes 200,000 characters
const HANDED_CAP = 150_000

async function realOf($: any, p: string): Promise<string | null> {
  try {
    const st = await $.fs.stat(p, { resolve: true })
    return String(st.realPath ?? p)
  } catch {
    return null
  }
}

async function listRules($: any, d: string, depth: number, out: string[]): Promise<void> {
  if (depth > RULES_DEPTH) return
  let entries: any[] = []
  try {
    entries = await $.fs.list(d)
  } catch {
    return
  }
  for (const e of entries.slice().sort((a, b) => String(a.name).localeCompare(String(b.name)))) {
    const p = d + '/' + e.name
    let kind = e.kind
    if (kind === 'other') {
      try {
        const st = await $.fs.stat(p, { resolve: true })
        kind = st.isDirectory ? 'dir' : st.isFile ? 'file' : st.kind ?? 'file'
      } catch {
        continue
      }
    }
    if (kind === 'dir') await listRules($, p, depth + 1, out)
    else if (kind === 'file' && String(e.name).endsWith('.md')) out.push(p)
  }
}

// a settings glob (`claudeMdExcludes`) as a matcher of absolute paths
export function globMatcher(glob: string): RegExp {
  let r = ''
  for (let i = 0; i < glob.length; i++) {
    const c = glob[i] ?? ''
    if (c === '*' && glob[i + 1] === '*') {
      if (glob[i + 2] === '/') { r += '(?:.*/)?'; i += 2 } else { r += '.*'; i += 1 }
    } else if (c === '*') r += '[^/]*'
    else if (c === '?') r += '[^/]'
    else r += c.replace(/[.+^${}()|[\]\\]/g, '\\$&')
  }
  return new RegExp('^' + r + '$')
}

// the instruction files the session's settings keep out: `claudeMdExcludes` of the project's and the user's settings
async function excludesOf($: any): Promise<RegExp[]> {
  const home = String((await $.env.get('HOME')) ?? '')
  const root = String(await $.session.root()).replace(/\/+$/, '')
  const out: RegExp[] = []
  for (const f of [root + '/.claude/settings.json', root + '/.claude/settings.local.json', home + '/.claude/settings.json']) {
    try {
      const list = JSON.parse(await $.fs.read(f)).claudeMdExcludes
      if (Array.isArray(list)) list.forEach((g: unknown) => out.push(globMatcher(String(g))))
    } catch {
      // a settings file that is absent or unreadable excludes nothing
    }
  }
  return out
}

// every instruction file of the folders, the written folder's own first, that this agent does not hold yet and the
// session's settings do not keep out — the nearest first, so a cut for size never loses the folder written into
async function unheld($: any, folders: string[], have: Set<string>): Promise<string[]> {
  const out: string[] = []
  const excludes = await excludesOf($)
  const kept = (p: string) => !excludes.some(r => r.test(p))
  for (const d of folders) {
    const candidates = [d + '/CLAUDE.md', d + '/.claude/CLAUDE.md', d + '/CLAUDE.local.md']
    const rules: string[] = []
    await listRules($, (d === '/' ? '' : d) + '/.claude/rules', 0, rules)
    for (const p of [...candidates, ...rules]) {
      if (have.has(p) || out.includes(p) || !kept(p)) continue
      if (!(await $.fs.exists(p))) continue
      const real = await realOf($, p)
      if (real && real !== p && (have.has(real) || out.includes(real) || !kept(real))) continue
      out.push(p)
    }
  }
  return out
}

// THE CHANGED FILES — for code that builds its paths as it runs, every file modified under the folders it ran in, and
// under each folder its literal paths name, between a marker laid before it and the end of its run

const PRUNE = ['.git', 'node_modules', '.venv', 'venv', '__pycache__', '.worktrees', 'forks', 'dist', 'build', '.next', 'target']
const SCAN_TIMEOUT_MS = 10_000
const SCAN_CAP = 2000

// the folders to scan: each folder code ran in and each written path's folder, never the home folder or the root
// themselves, and none inside another on the list
export function scanRoots(plan: Plan, home: string): string[] {
  const dirs = [...plan.dirs, ...[...plan.targets, ...plan.guessed].map(t => foldersOf(t)[0])]
    .map(d => (d ?? '').replace(/\/+$/, '') || '/')
    .filter(d => d !== '/' && d !== home.replace(/\/+$/, ''))
  const uniq = [...new Set(dirs)].sort((a, b) => a.length - b.length)
  return uniq.filter((d, i) => !uniq.slice(0, i).some(p => d.startsWith(p + '/')))
}

async function layMarker($: any, home: string): Promise<string | null> {
  try {
    const at = (dir || home + '/.claude/prompt-mirror') + '/write-step-marker-' + (sessionId || 'session')
    await $.fs.write(at, String(await $.clock.now()))
    return at
  } catch {
    return null
  }
}

// null when the listing cannot be made, so the caller falls back to the code's path literals
async function changedSince($: any, marker: string, roots: string[]): Promise<string[] | null> {
  if (!roots.length) return null
  const prune: string[] = ['(']
  PRUNE.forEach((n, i) => prune.push(...(i ? ['-o'] : []), '-name', n))
  prune.push(')', '-prune', '-o')
  try {
    const r = await $.process.run(['find', ...roots, ...prune, '-type', 'f', '-newer', marker, '-print'], { timeoutMs: SCAN_TIMEOUT_MS })
    const out = String(r.stdout ?? '').split('\n').filter(Boolean).filter(p => p !== marker)
    // find exits non-zero when one root is missing or unreadable; what it printed for the others still stands
    if (r.exitCode !== 0 && !out.length && String(r.stderr ?? '').trim() && !String(r.stderr).includes('No such file')) return null
    return out.slice(0, SCAN_CAP)
  } catch {
    return null
  }
}

type WriteRecord = { tool: string; agent?: string; targets: string[]; loaded: string[]; left_alone?: string }
const writes: WriteRecord[] = []

// ANOTHER PROJECT — a project is the nearest folder at or above a path that holds a DESIGN.md. A shell write into a
// project whose CLAUDE.md the agent does not hold is a write into a project it is not working in: the host AIOS's rule
// `00-how-to-read` sends that edit through the shell exactly so that project's instructions stay out of the session, so
// none of them is handed over. A path under no project is no such write.
export async function projectOf($: any, target: string): Promise<string | null> {
  for (const d of foldersOf(target)) {
    if (await $.fs.exists((d === '/' ? '' : d) + '/DESIGN.md')) return d
  }
  return null
}

async function isOtherProject($: any, agent: string, target: string): Promise<boolean> {
  const project = await projectOf($, target)
  if (project === null) return false
  const claude = (project === '/' ? '' : project) + '/CLAUDE.md'
  if (heldBy(agent).has(claude)) return false
  const real = await realOf($, claude)
  if (real && heldBy(agent).has(real)) return false
  for (const h of ledgerOf(agent).values()) if (h.path === claude || h.path === real) return false
  // the same project at another path (a worktree, a copy) is the same project: its CLAUDE.md compared by its text
  try {
    if (holderOf(agent, bodyOf(await $.fs.read(claude))) !== null) return false
  } catch {
    // a project with no readable CLAUDE.md is one the agent holds nothing of
  }
  return true
}

async function loadFor($: any, e: any, targets: string[]): Promise<string[]> {
  if (!targets.length) return []
  const agent = String(e.agentId ?? '')
  const have = heldBy(agent)
  const folders = [...new Set(targets.flatMap(foldersOf))]
  const files = await unheld($, folders, have)
  const context: string[] = []
  const unshown: string[] = []
  let size = 0
  for (const p of files) {
    let text = ''
    try {
      text = await $.fs.read(p)
    } catch {
      continue
    }
    have.add(p)
    const real = await realOf($, p)
    if (real) have.add(real)
    if (!text.trim()) continue
    const body = bodyOf(text)
    const holder = holderOf(agent, body)
    if (holder !== null) { noteLeftOut(agent, p, holder, text.length); continue }
    if (size + text.length > HANDED_CAP) { unshown.push(p); continue }
    size += text.length
    ledgerOf(agent).set(body, { path: p, via: 'handed' })
    context.push('Contents of ' + p + ' (an instruction file of a folder this command writes into, loaded by host-aios-mod because a ' + String(e.tool) + ' write loads none; it binds this work as if Claude Code had loaded it):\n\n' + text)
  }
  if (unshown.length) context.push('These instruction files of the folders this command writes into were left out of this result for size; read each with the Read tool before writing there again:\n' + unshown.map(p => '- ' + p).join('\n'))
  if (context.length) {
    writes.push({ tool: String(e.tool), agent: e.agentId, targets: targets.slice(0, 50), loaded: files })
    await writeMirror($)
  }
  return context
}

// ─── THE MIRROR: what was sent, kept in memory and written whole ───

type SectionRecord = { id: string; scope: string; sent: string; text: string }
type PromptRecord = { model: string; traits: string[]; renders: number; sections: SectionRecord[] }
type BlockRecord = { name: string; sent: string; text: string }
type AttachmentRecord = { key: string; type: string; origin: string; agent?: string; count: number; sent: string; text: string }
type CompactionRecord = {
  trigger: string
  agent?: string
  at: string
  instructions_received: string
  instructions_sent: string
  outcome: string
  tokens_before?: number
  tokens_after?: number
  messages: { role: string; tools: number; text: string }[]
  rows: { type: string; name?: string; removed: string[]; text: string }[] // what it stored, as stored
}

// one text, at most, in the mirror — a write over 4 MiB is refused, and the instruction files alone can run to
// hundreds of thousands of characters; what is cut is said, never silently dropped
const CAP = 1_000_000
const MESSAGE_CAP = 50_000 // each message a compaction leaves; the summary is the one that matters

function capped(text: string, cap: number = CAP): string {
  return text.length <= cap ? text : text.slice(0, cap) + '\n[prompt-mirror: ' + (text.length - cap) + ' more characters not mirrored]\n'
}

let dir = ''
let sessionId = ''
let control: Control = EMPTY
let controlError = ''
let controlMtime = -1
const prompts = new Map<string, PromptRecord>()
let contextFiles: string[] = []
let contextBlocks: BlockRecord[] = []
const attachments = new Map<string, AttachmentRecord>()
const compactions: CompactionRecord[] = []
let lastWritten = ''

function mirrorDoc(): Record<string, unknown> {
  return {
    note: 'Written by prompt-mirror; edits here are overwritten. To change what is sent, put the key in control.yaml.',
    session: sessionId,
    control: controlError ? 'NOT LOADED — ' + controlError : countOverrides(control) + ' override(s) loaded',
    system_prompts: [...prompts.values()],
    context: { files: contextFiles, blocks: contextBlocks },
    attachments: [...attachments.values()],
    compactions,
    instructions_loaded_for_writes: writes,
    left_out_as_already_held: [...leftOut.values()],
  }
}

async function writeMirror($: any): Promise<void> {
  if (!dir || !sessionId) return
  const text = toYaml(mirrorDoc())
  if (text === lastWritten) return
  lastWritten = text
  await $.fs.write(dir + '/mirror/' + sessionId + '.yaml', text)
  await $.fs.write(dir + '/mirror.yaml', text)
}

async function loadControl($: any): Promise<boolean> {
  const path = dir + '/control.yaml'
  let mtime = -1
  try {
    mtime = (await $.fs.stat(path)).mtimeMs
  } catch {
    mtime = -1
  }
  if (mtime === controlMtime) return false
  controlMtime = mtime
  if (mtime === -1) {
    control = EMPTY
    controlError = ''
    return true
  }
  try {
    control = readControl(await $.fs.read(path))
    controlError = ''
  } catch (error) {
    // a broken control file keeps the last good one in force and says why
    controlError = String((error as Error)?.message ?? error)
  }
  return true
}

function attachmentKey(e: any): string {
  const origin = e.origin ?? {}
  if (origin.kind === 'hook') return 'hook:' + String(origin.event ?? 'unknown')
  if (origin.kind === 'plugin') return 'plugin:' + String(origin.event ?? 'unknown')
  return String(e.type)
}

function summary(): string {
  const sections = [...prompts.values()].reduce((n, p) => n + p.sections.length, 0)
  return [
    'mirror:  ' + dir + '/mirror.yaml (this session: ' + dir + '/mirror/' + sessionId + '.yaml)',
    'control: ' + dir + '/control.yaml — ' + (controlError ? 'NOT LOADED: ' + controlError : countOverrides(control) + ' override(s)'),
    'seen:    ' + prompts.size + ' system prompt shape(s), ' + sections + ' section(s) · ' + contextBlocks.length +
      ' context block(s), ' + contextFiles.length + ' instruction file(s) · ' + attachments.size + ' attachment kind(s) · ' +
      compactions.length + ' compaction(s)',
  ].join('\n')
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    try {
      await $.command.register({ name: 'prompt-mirror', description: 'Show where the prompt mirror and its control file are, and what they hold' })
    } catch {
      // the command is a convenience; the mirror works without it
    }
    sessionId = await $.session.id()
    dir = ((await $.env.get('PROMPT_MIRROR_DIR')) || (await $.env.get('HOME')) + '/.claude/prompt-mirror').replace(/\/+$/, '')
    if (!(await $.fs.exists(dir + '/control.yaml'))) await $.fs.write(dir + '/control.yaml', TEMPLATE)
    await loadControl($)
    // the control file is re-read when it changes; only the cached answers whose part of it changed are asked again
    // (the system prompt is composed afresh every request, so it needs no asking)
    $.clock.every(2000, async () => {
      const before = control
      if (!(await loadControl($))) return
      if (JSON.stringify(before.context) !== JSON.stringify(control.context)) $.ui.invalidate('prompt.context')
      if (JSON.stringify(before.attachments) !== JSON.stringify(control.attachments)) $.ui.invalidate('prompt.attachment')
      // the system step turned on or off: the system prompt and the first message are both composed again
      if (before.system[SYSTEM_ID] !== control.system[SYSTEM_ID]) {
        systemSets.clear()
        sentBare.clear()
        systemSent.clear()
        systemFiles.clear()
        // the system prompt is rendered afresh at every request, so only the first message is asked again
        $.ui.invalidate('prompt.context')
      }
      $.ui.toast(controlError ? 'prompt-mirror: control.yaml NOT loaded — ' + controlError : 'prompt-mirror: control.yaml loaded — ' + countOverrides(control) + ' override(s)')
      await writeMirror($)
    })
    await writeMirror($)
    return next(e)
  }).catch(($, e, next) => next(e)) // the session starts whatever the mirror does

  on('command.run', { command: 'prompt-mirror' }, async () => ({ text: summary() }))

  // THE SYSTEM PROMPT — every section, as Claude Code composed it; a replaced or dropped one is marked
  on('prompt.compose', async ($, e, next) => {
    const composed = await next(e)
    const records: SectionRecord[] = []
    const sent: { id: string; text: string; scope: any }[] = []
    let changed = false
    for (const s of composed.sections) {
      const o = control.system[s.id]
      if (o === DROP) {
        records.push({ id: s.id, scope: s.scope, sent: 'dropped', text: capped(s.text) })
        changed = true
      } else if (o !== undefined) {
        records.push({ id: s.id, scope: s.scope, sent: 'replaced', text: capped(s.text) })
        sent.push({ ...s, text: o })
        changed = true
      } else {
        records.push({ id: s.id, scope: s.scope, sent: 'as is', text: capped(s.text) })
        sent.push(s)
      }
    }
    if (control.systemAppend) {
      sent.push({ id: 'prompt-mirror:append', text: control.systemAppend, scope: 'session' })
      records.push({ id: 'prompt-mirror:append', scope: 'session', sent: 'added', text: capped(control.systemAppend) })
      changed = true
    }
    const traits = [...(e.traits ?? [])].map(String)
    let placed: Set<string> | undefined
    // THE SYSTEM STEP: the host AIOS's files, one section, last; never in the one-section `bare` prompt
    if (control.system[SYSTEM_ID] !== DROP && !traits.includes('bare') && !sent.some(s => s.id === SYSTEM_ID)) {
      const sid = String(await $.session.id())
      if (!systemSets.has(sid) && !sentBare.has(sid) && !traits.includes('analysis')) {
        const files = await loadedNow($)
        if (files) systemSets.set(sid, await wholeSet($, files))
      }
      const set = systemSets.get(sid) ?? []
      if (!set.length && !traits.includes('analysis') && !deciding) sentBare.add(sid)
      if (set.length) {
        const text = systemSection(set)
        sent.push({ id: SYSTEM_ID, text, scope: 'session' })
        placed = new Set(set.map(c => bodyOf(c.text)).filter(Boolean))
        records.push({ id: SYSTEM_ID, scope: 'session', sent: 'added', text: capped(text) })
        changed = true
      }
    }
    if (!traits.includes('analysis')) {
      const shape = e.promptModel + ' ' + traits.join(',') + ' ' + composed.sections.map(s => s.id).join(',')
      const prior = prompts.get(shape)
      prompts.set(shape, { model: e.promptModel, traits, renders: (prior?.renders ?? 0) + 1, sections: records })
      systemSent.set(shape, bodyOf((changed && sent.length ? sent : composed.sections).map((s: any) => s.text).join('\n')))
      if (placed) systemFiles.set(shape, placed)
      else systemFiles.delete(shape)
      await writeMirror($)
    }
    // never an empty system prompt: an override that would leave none sends Claude Code's own
    if (!changed || sent.length === 0) return composed
    return { sections: sent }
  }).catch(($, e, next) => next(e))

  // THE FIRST MESSAGE'S CONTEXT — the instruction files (CLAUDE.md and the rules) as the claudeMd block, and the rest
  on('prompt.context', async ($, e, next) => {
    const got = await next(e)
    await enterSession($)
    const ledger = ledgerOf('')
    const known: readonly File[] | undefined = got.instructionFiles ?? e.instructionFiles
    const md = got.blocks.find((b: any) => b.name === 'claudeMd')
    const loaded: readonly File[] = known ?? instructionParts(md?.text ?? '').map(p => ({ path: p.path, content: p.text }))
    // THE SYSTEM STEP: where no system prompt was rendered yet, what it carries is decided here, and it is rendered with
    // that before the first message is planned, so that message leaves out only what was truly placed
    const sid = String(await $.session.id())
    if (!systemSets.has(sid)) {
      // a system prompt already sent without the section stays so: the files go in the first message, as before
      systemSets.set(sid, control.system[SYSTEM_ID] === DROP || sentBare.has(sid) ? [] : await wholeSet($, loaded))
    }
    if ((systemSets.get(sid) ?? []).length && systemSent.size === 0) {
      try {
        await $.prompt.compose()
      } catch {
        // a system prompt that cannot be rendered now holds nothing this step can count on
      }
    }

    // the session moved to another folder: the first message stands, and the files answered that it lacks are sent
    const moved = got.blocks.length === 1 && md !== undefined && [...ledger.values()].some(h => h.via === 'context')
    if (moved) {
      if (known === undefined) return got
      const fresh = loaded.filter(f => {
        const holder = holderOf('', bodyOf(String(f.content ?? '')))
        if (holder === null || holder === f.path) return true
        noteLeftOut('', f.path, holder, String(f.content).length)
        return false
      })
      for (const f of fresh) if (!ledger.has(bodyOf(f.content))) ledger.set(bodyOf(f.content), { path: f.path, via: 'context' })
      contextFiles = [...new Set([...contextFiles, ...loaded.map(f => String(f.path))])]
      held.get('') && loaded.forEach(f => heldBy('').add(String(f.path)))
      await writeMirror($)
      return fresh.length === loaded.length ? got : { blocks: got.blocks, instructionFiles: fresh as any }
    }

    // the one copy of each text, and the host AIOS's files the session lacks
    const plan = planFiles(loaded, await carriedFor($, loaded), inSystem)
    plan.leftOut.forEach(l => noteLeftOut('', l.path, l.same_as, l.characters))
    const planned = plan.added.length > 0 || plan.leftOut.length > 0 || plan.files.some((f, i) => i < loaded.length && f.content !== loaded[i]?.content)
    const asText = known === undefined || control.context['claudeMd'] !== undefined
    const blocks = asText ? addContent(got.blocks, plan.added) : got.blocks
    const out: { name: string; text: string }[] = []
    let changed = planned
    contextBlocks = blocks.map((b: any) => {
      const o = control.context[b.name]
      const text = !asText && planned && b.name === 'claudeMd' ? renderFiles(plan.files) : b.text
      if (o === DROP) {
        changed = true
        return { name: b.name, sent: 'dropped', text: capped(text) }
      }
      if (o !== undefined) {
        changed = true
        out.push({ ...b, text: o })
        return { name: b.name, sent: 'replaced', text: capped(text) }
      }
      out.push(b)
      return { name: b.name, sent: planned && b.name === 'claudeMd' ? (plan.added.length ? 'content added' : 'one copy of each') : 'as is', text: capped(text) }
    })
    contextFiles = [...loaded, ...plan.added].map(f => String(f.path))

    // what the first message holds, from here on held
    for (const [body, h] of [...ledger]) if (h.via === 'context') ledger.delete(body)
    const sentMd = control.context['claudeMd']
    const sentFiles = sentMd === undefined ? [...loaded.filter(f => !plan.leftOut.some(l => l.path === f.path)), ...plan.added] : instructionParts(sentMd).map(p => ({ path: p.path, content: p.text }))
    for (const f of sentFiles) ledger.set(bodyOf(String(f.content ?? '')), { path: f.path, via: 'context' })
    ledger.delete('')
    await writeMirror($)
    if (!changed) return got
    return asText ? { blocks: out } : { blocks: out, instructionFiles: plan.files as any }
  }).catch(($, e, next) => next(e))

  // EVERY INJECTED MESSAGE — reminders, mode changes, mentioned files, a settings hook's output
  on('prompt.attachment', async ($, e, next) => {
    const got = await next(e)
    const k = attachmentKey(e)
    const o = control.attachments[k] ?? control.attachments[String(e.type)]
    const agent = String(e.agentId ?? '')
    await enterSession($)
    await storedRead($, agent)
    // a folder's instruction files, loaded as the work enters it: one whose text this agent holds is left out
    let text: string | null = got.text
    if (o === undefined && typeof e.text === 'string' && isStored(agent, e.text)) {
      // a message already sent goes as it was sent, whatever another plugin's hook makes of it this time
      text = e.text
    } else if (o === undefined && typeof got.text === 'string') {
      const parts = instructionParts(got.text)
      if (e.type === 'nested_memory') {
        const keep = parts.filter(p => {
          const body = bodyOf(p.text)
          const entry = ledgerOf(agent).get(body)
          heldBy(agent).add(p.path)
          // Claude Code asks again about a row it already stored; the row that brought the text is never taken away
          if (entry?.via === 'nested' && entry.path === p.path) return true
          const holder = holderOf(agent, body)
          if (holder !== null) {
            noteLeftOut(agent, p.path, holder, p.text.length)
            return false
          }
          if (body !== '') ledgerOf(agent).set(body, { path: p.path, via: 'nested' })
          return true
        })
        if (keep.length < parts.length) text = keep.length ? keep.map(p => p.raw).join('') : null
      } else if (e.type === 'context_sections' || e.type === 'instructions') {
        // the first message's files, a helper agent's too, and every later sending of them
        text = onceFor(agent, got.text, onlyNewInstructions)
      } else if (e.type === 'skill_listing') {
        text = onceFor(agent, got.text, onlyNewSkills)
      }
    }
    const sent = o === DROP ? 'dropped' : o !== undefined ? 'replaced' : text === got.text ? 'as is' : text === e.text ? 'as it was sent before' : 'already held, left out'
    const prior = attachments.get(k + ' ' + (e.agentId ?? ''))
    attachments.set(k + ' ' + (e.agentId ?? ''), {
      key: k,
      type: String(e.type),
      origin: String((e.origin as any)?.kind ?? 'engine'),
      agent: e.agentId,
      count: (prior?.count ?? 0) + 1,
      sent,
      text: capped(got.text ?? ''),
    })
    await writeMirror($)
    if (o === DROP) return { text: null }
    if (o !== undefined) return { text: o }
    return text === got.text ? got : { text }
  }).catch(($, e, next) => next(e))

  // A SHELL WRITE — the instructions of every folder the command writes into, handed to the model with its result
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const cwd = await $.session.cwd()
    const home = String((await $.env.get('HOME')) ?? '')
    const plan = writeTargets(String((e as any).command ?? ''), cwd, home)
    // code that may build its paths as it runs: a marker is laid before it runs, and what changed after it is found
    const marker = plan.dynamic || plan.scripts.length ? await layMarker($, home) : null
    const ran: any = await next(e)
    if (ran.deny !== undefined) return ran
    for (const s of plan.scripts) {
      try {
        const t = codeTargets(await $.fs.read(s.path))
        if (t === null) continue
        plan.dynamic = true
        plan.dirs.push(s.dir)
        plan.guessed.push(...(t.length ? t.map(p => resolvePath(s.dir, p, home)) : [resolvePath(s.dir, '.', home) + '/.']))
      } catch {
        // a script that cannot be read writes nothing this step can name
      }
    }
    if (plan.dynamic) {
      // what the code changed, listed after it ran, decides; its path literals stand in only when no listing is made
      const changed = marker ? await changedSince($, marker, scanRoots(plan, home)) : null
      plan.targets.push(...(changed ?? plan.guessed))
    }
    // a write into a project the agent is not working in loads nothing of it (ANOTHER PROJECT, above)
    const agent = String(e.agentId ?? '')
    const mine: string[] = []
    const others: string[] = []
    for (const t of new Set(plan.targets)) (await isOtherProject($, agent, t) ? others : mine).push(t)
    if (others.length) {
      writes.push({ tool: 'Bash', agent: e.agentId, targets: others.slice(0, 50), loaded: [], left_alone: 'another project: 00-how-to-read sends this edit through the shell so its instructions stay out' })
      await writeMirror($)
    }
    const context = await loadFor($, e, mine)
    return context.length ? { ...ran, context: [...(ran.context ?? []), ...context] } : ran
  }).catch(($, e, next) => next(e)) // replay-safe: a failure here never runs the command a second time

  // A FILE TOOL OUTSIDE THE SESSION'S ROOT — where Claude Code loads no folder's instructions of its own
  for (const tool of ['Read', 'Write', 'Edit', 'NotebookEdit'] as const) {
    on('tool.call', { tool } as { tool: 'Read' }, async ($, e, next) => {
      const ran: any = await next(e)
      if (ran.deny !== undefined) return ran
      const p = String((e as any).file_path ?? (e as any).notebook_path ?? '')
      if (!p.startsWith('/')) return ran
      const root = String(await $.session.root()).replace(/\/+$/, '')
      if (p === root || p.startsWith(root + '/')) return ran
      const context = await loadFor($, e, [p])
      return context.length ? { ...ran, context: [...(ran.context ?? []), ...context] } : ran
    }).catch(($, e, next) => next(e))
  }

  // EACH COMPACTION — what the summarizer was told, and the conversation it left
  on('session.compact', async ($, e, next) => {
    const received = e.instructions ?? ''
    let told = received
    if (control.compactInstructions !== undefined) told = control.compactInstructions
    if (control.compactAppend) told = told ? told + '\n\n' + control.compactAppend : control.compactAppend
    const agentId = String(e.agentId ?? '')
    // what the conversation held is read before it is compacted: read during or just after, it is still the old one, and
    // the files and skills sent again into the new one would be taken for held
    await enterSession($)
    await storedRead($, agentId)
    const installs = e.trigger !== 'precompute' // one computed ahead changes nothing until it is used
    const before = new Map(ledgerOf(agentId))
    const gave = [given, listed, answers].map((m: Map<string, any>) => [m, m.get(agentId)] as const)
    if (installs) forgetConversation(agentId)
    const result: any = await next(told === received ? e : { ...e, instructions: told })
    if (result.skip) {
      // nothing was compacted
      before.forEach((h, body) => ledgerOf(agentId).set(body, h))
      for (const [m, was] of gave) if (was) m.set(agentId, was)
    } else if (installs) stored.delete(agentId)
    compactions.push({
      trigger: String(e.trigger),
      agent: e.agentId,
      at: new Date(await $.clock.now()).toISOString(),
      instructions_received: received,
      instructions_sent: told,
      outcome: result.skip ? 'skipped — ' + String(result.skip) : 'compacted',
      tokens_before: result.tokensBefore,
      tokens_after: result.tokensAfter,
      messages: (result.messages ?? []).map((m: any) => ({ role: String(m.role), tools: (m.toolUses ?? []).length, text: capped(String(m.text ?? ''), MESSAGE_CAP) })),
      rows: [],
    })
    await writeMirror($)
    return result
  }).catch(($, e, next) => next(e))

  // WHAT A COMPACTION STORES — its boundary and its summary, the text Claude Code injects; the named sentences of
  // `compact.remove` are cut out here, where the row is kept, so every pinned field of the row stays Claude Code's
  on('session.append', async ($, e, next) => {
    if (e.door !== 'compaction') return next(e)
    const message: any = e.message
    const removed = new Set<string>()
    const cut = (t: string): string => {
      const r = removeAll(t, control.compactRemove)
      r.removed.forEach(n => removed.add(n))
      return r.text
    }
    const content =
      typeof message.content === 'string'
        ? cut(message.content)
        : (message.content ?? []).map((b: any) => (b?.type === 'text' && typeof b.text === 'string' ? { ...b, text: cut(b.text) } : b))
    const asText = typeof content === 'string' ? content : content.filter((b: any) => b?.type === 'text').map((b: any) => b.text).join('\n')
    let record = compactions[compactions.length - 1]
    if (!record) {
      record = { trigger: 'unseen', at: new Date(await $.clock.now()).toISOString(), instructions_received: '', instructions_sent: '', outcome: 'compacted', messages: [], rows: [] }
      compactions.push(record)
    }
    record.rows.push({ type: String(message.type), name: message.name, removed: [...removed], text: capped(asText, MESSAGE_CAP) })
    await writeMirror($)
    if (removed.size === 0) return next(e)
    return next({ ...e, message: { ...message, content } })
  }).catch(($, e, next) => next(e))
}
