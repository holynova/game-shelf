// Send Home to the actual range control in the isolated WebView. Native focus can
// otherwise follow the harmless fixture game launched earlier in the smoke test.
import { readFile } from 'node:fs/promises'
import { join } from 'node:path'

const file = join(process.argv[2], 'WebView2', 'EBWebView', 'DevToolsActivePort')
const [port] = (await readFile(file, 'utf8')).trim().split(/\s+/)
const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
const page = pages.find(p => p.type === 'page' && p.url.endsWith('/desktop.html'))
const socket = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => {
  socket.onopen = resolve
  socket.onerror = reject
})
let id = 0
function call(method, params) {
  return new Promise((resolve, reject) => {
    const request = ++id
    socket.onmessage = event => {
      const reply = JSON.parse(event.data)
      if (reply.id === request) reply.error ? reject(new Error(reply.error.message)) : resolve(reply.result)
    }
    socket.send(JSON.stringify({ id: request, method, params }))
  })
}
try {
  await call('Runtime.evaluate', {expression: "document.querySelector('#columns').focus()"})
  for (const type of ['keyDown', 'keyUp']) {
    await call('Input.dispatchKeyEvent', {type, key: 'Home', code: 'Home', windowsVirtualKeyCode: 36})
  }
} finally {
  socket.close()
}
