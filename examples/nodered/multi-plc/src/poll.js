// Reads one PLC, one request at a time. drivers.mjs copies this file into the "Poll" function nodes.
// A PLC refuses a whole request if one address in it is wrong. The request is then split until that
// address is found, so the other values stay visible. Every call receives the time, for the tests.
const WAIT_MS = 2500 // longer than the time limits of the PLC nodes
const RECHECK_MS = 5000 // a refused address may exist after the next download to the PLC

/** `groups` are lists of items. Each list is read with one request. An item has at least a `key`. */
const newPoll = groups => ({ first: groups, groups, refused: {}, queue: [], values: {}, number: 0, sentAt: 0, checkedAt: 0, checks: 0 })

function next (state, now) {
  if (!state.queue.length) return { sample: { values: state.values, refused: Object.fromEntries(Object.entries(state.refused).map(([key, r]) => [key, r.reason])) } }
  state.sentAt = now
  state.number++
  return { group: state.queue[0] }
}

/** Every 0.5 s. Returns { group } to read, { sample } when there is nothing to read, or {} while an answer is due. */
function tick (state, now) {
  if (state.sentAt && now - state.sentAt < WAIT_MS) return {}
  state.queue = [...state.groups]
  state.values = {}
  const refused = Object.values(state.refused)
  if (refused.length && now - state.checkedAt >= RECHECK_MS) {
    state.queue.push([refused[state.checks++ % refused.length].item])
    state.checkedAt = now
  }
  return next(state, now)
}

/** The PLC answered the last request with these values. */
function answer (state, values, now) {
  const group = state.queue.shift()
  Object.assign(state.values, values)
  // An address that works again: read everything together again and find the ones that are still refused.
  if (group.some(item => state.refused[item.key])) state.groups = state.first
  for (const item of group) delete state.refused[item.key]
  return next(state, now)
}

/** The PLC refused the last request. */
function refuse (state, reason, now) {
  const group = state.queue.shift()
  const half = Math.ceil(group.length / 2)
  const parts = group.length > 1 ? [group.slice(0, half), group.slice(half)] : []
  if (!parts.length) {
    if (!Object.keys(state.refused).length) state.checkedAt = now
    state.refused[group[0].key] = { item: group[0], reason }
  }
  state.groups = state.groups.flatMap(g => g === group ? parts : [g])
  state.queue.unshift(...parts)
  return next(state, now)
}

/** No usable answer, for example a lost connection. The round is dropped, so the last values become old. */
function lose (state) { state.sentAt = 0 }

if (typeof module !== 'undefined') module.exports = { newPoll, tick, answer, refuse, lose }
