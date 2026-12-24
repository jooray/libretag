// No test talks to a real relay: only sockets to this machine (tools/devrelay.mjs) open, any other fails at once.
const Real = globalThis.WebSocket;
globalThis.WebSocket = class extends Real {
  constructor(url, ...rest) {
    if (!/^ws:\/\/127\.0\.0\.1:/.test(String(url))) throw new Error('tests must not connect to ' + url);
    super(url, ...rest);
  }
};
