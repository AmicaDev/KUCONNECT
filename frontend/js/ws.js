// WebSocket client helper with automatic reconnect and message handlers.

export class ChatWebSocketClient {
  constructor(threadId, { onMessage, onTyping, onOpen, onClose } = {}) {
    this.threadId = threadId;
    this.onMessage = onMessage;
    this.onTyping = onTyping;
    this.onOpen = onOpen;
    this.onClose = onClose;
    this.ws = null;
    this.shouldReconnect = true;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
    this.connect();
  }

  connect() {
    if (!this.threadId) return;
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${location.host}/ws/chat/${this.threadId}/`;

    try {
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.reconnectAttempts = 0;
        this.onOpen && this.onOpen();
      };

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "message") {
            this.onMessage && this.onMessage(data);
          } else if (data.type === "typing") {
            this.onTyping && this.onTyping(data);
          }
        } catch (e) {
          console.warn("WS parse error:", e);
        }
      };

      this.ws.onclose = () => {
        this.onClose && this.onClose();
        if (this.shouldReconnect && this.reconnectAttempts < this.maxReconnectAttempts) {
          this.reconnectAttempts++;
          const timeout = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 10000);
          setTimeout(() => this.connect(), timeout);
        }
      };

      this.ws.onerror = () => {
        try {
          this.ws?.close();
        } catch (e) {}
      };
    } catch (err) {
      console.warn("WebSocket not supported or connection failed, falling back to HTTP:", err);
    }
  }

  sendMessage(body) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ action: "message", body, created_at: new Date().toISOString() }));
      return true;
    }
    return false;
  }

  sendTyping(isTyping = true) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ action: "typing", is_typing: isTyping }));
    }
  }

  close() {
    this.shouldReconnect = false;
    if (this.ws) {
      try {
        this.ws.close();
      } catch (e) {}
      this.ws = null;
    }
  }
}
