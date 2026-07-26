/**
 * SmartShop Chat — WebSocket client, message rendering, UI interactions.
 */

class SmartChat {
    constructor() {
        this.ws = null;
        this.customerId = null;
        this.conversationId = null;
        this.customerName = '';
        this.isOpen = false;
        this.selectedRating = 0;

        // DOM elements
        this.widget = document.getElementById('chat-widget');
        this.toggle = document.getElementById('chat-toggle');
        this.window = document.getElementById('chat-window');
        this.messages = document.getElementById('chat-messages');
        this.input = document.getElementById('message-input');
        this.sendBtn = document.getElementById('send-btn');
        this.typingIndicator = document.getElementById('typing-indicator');
        this.statusText = document.getElementById('status-text');
        this.customerSelect = document.getElementById('customer-select');
        this.quickReplies = document.getElementById('quick-replies');
        this.ratingModal = document.getElementById('rating-modal');
        this.inputHint = document.getElementById('input-hint');
        this.unreadBadge = document.getElementById('unread-badge');
        this.minimizeBtn = document.getElementById('minimize-btn');
        this.newChatBtn = document.getElementById('new-chat-btn');

        this.init();
    }

    init() {
        // Load customers
        this.loadCustomers();

        // Event listeners
        this.toggle.addEventListener('click', () => this.toggleChat());
        this.minimizeBtn.addEventListener('click', () => this.toggleChat());
        this.sendBtn.addEventListener('click', () => this.sendMessage());
        this.input.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        this.customerSelect.addEventListener('change', (e) => {
            if (e.target.value) {
                this.connectCustomer(e.target.value);
            }
        });

        // Quick replies
        this.quickReplies.querySelectorAll('.quick-reply-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const msg = btn.getAttribute('data-message');
                this.input.value = msg;
                this.sendMessage();
            });
        });

        // Rating
        document.querySelectorAll('.star').forEach(star => {
            star.addEventListener('click', () => {
                this.selectedRating = parseInt(star.dataset.rating);
                this.updateStars();
                document.getElementById('rating-submit').disabled = false;
            });
            star.addEventListener('mouseenter', () => {
                this.highlightStars(parseInt(star.dataset.rating));
            });
            star.addEventListener('mouseleave', () => {
                this.highlightStars(this.selectedRating);
            });
        });

        document.getElementById('rating-submit').addEventListener('click', () => {
            this.submitRating();
        });

        document.getElementById('rating-skip').addEventListener('click', () => {
            this.ratingModal.style.display = 'none';
        });

        // New chat
        this.newChatBtn.addEventListener('click', () => {
            this.startNewChat();
        });
    }

    async loadCustomers() {
        try {
            const res = await fetch('/api/admin/customers');
            const data = await res.json();
            this.customerSelect.innerHTML = '<option value="">— Select a customer —</option>';
            data.customers.forEach(c => {
                const opt = document.createElement('option');
                opt.value = c.id;
                opt.textContent = `${c.name} (${c.email})`;
                this.customerSelect.appendChild(opt);
            });
        } catch (err) {
            console.error('Failed to load customers:', err);
            this.customerSelect.innerHTML = '<option value="">Error loading customers</option>';
        }
    }

    connectCustomer(customerId) {
        // Close existing connection
        if (this.ws) {
            this.ws.close();
        }

        this.customerId = customerId;
        this.clearMessages();

        // Connect WebSocket
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${location.host}/ws/chat/${customerId}`;

        this.ws = new WebSocket(wsUrl);
        this.statusText.textContent = 'Connecting...';
        this.statusText.style.color = 'var(--warning)';

        this.ws.onopen = () => {
            this.statusText.textContent = 'Online';
            this.statusText.style.color = 'var(--success)';
            this.input.disabled = false;
            this.sendBtn.disabled = false;
            this.inputHint.textContent = 'Press Enter to send';
        };

        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
        };

        this.ws.onclose = () => {
            this.statusText.textContent = 'Disconnected';
            this.statusText.style.color = 'var(--danger)';
            this.input.disabled = true;
            this.sendBtn.disabled = true;
            this.inputHint.textContent = 'Connection lost. Select a customer to reconnect.';
        };

        this.ws.onerror = (err) => {
            console.error('WebSocket error:', err);
            this.statusText.textContent = 'Error';
            this.statusText.style.color = 'var(--danger)';
        };
    }

    handleMessage(data) {
        switch (data.type) {
            case 'connected':
                this.conversationId = data.conversation_id;
                this.customerName = data.customer_name;
                // Load history
                if (data.history && data.history.length > 0) {
                    data.history.forEach(msg => {
                        this.appendMessage(msg.role, msg.content, msg.created_at, false);
                    });
                }
                // Auto open chat on connect
                if (!this.isOpen) {
                    this.toggleChat();
                }
                break;

            case 'typing':
                this.typingIndicator.style.display = data.status ? 'flex' : 'none';
                if (data.status) {
                    this.scrollToBottom();
                }
                break;

            case 'agent_response':
                this.typingIndicator.style.display = 'none';
                this.appendMessage('agent', data.message, data.timestamp);
                // Show unread badge if chat is closed
                if (!this.isOpen) {
                    this.unreadBadge.style.display = 'flex';
                }
                break;

            case 'rating_received':
                this.ratingModal.style.display = 'none';
                this.appendSystemMessage(data.message);
                break;

            case 'error':
                this.appendSystemMessage(`⚠️ ${data.message}`);
                break;
        }
    }

    sendMessage() {
        const text = this.input.value.trim();
        if (!text || !this.ws || this.ws.readyState !== WebSocket.OPEN) return;

        // Send to server
        this.ws.send(JSON.stringify({ message: text }));

        // Show in UI
        this.appendMessage('customer', text);

        // Clear input
        this.input.value = '';
        this.input.focus();
    }

    appendMessage(role, content, timestamp, animate = true) {
        // Remove welcome message if present
        const welcome = this.messages.querySelector('.welcome-message');
        if (welcome) welcome.remove();

        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role}`;
        if (!animate) msgDiv.style.animation = 'none';

        const avatar = role === 'agent' ? '🤖' : '👤';

        // Format content - convert markdown bold to HTML
        let formattedContent = this.formatContent(content);

        const time = timestamp ? new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        msgDiv.innerHTML = `
            <div class="message-avatar">${avatar}</div>
            <div>
                <div class="message-content">${formattedContent}</div>
                <div class="message-time">${time}</div>
            </div>
        `;

        this.messages.appendChild(msgDiv);
        this.scrollToBottom();
    }

    appendSystemMessage(text) {
        const msgDiv = document.createElement('div');
        msgDiv.className = 'message agent';
        msgDiv.innerHTML = `
            <div class="message-avatar">ℹ️</div>
            <div>
                <div class="message-content" style="background: rgba(59,130,246,0.15); border-color: rgba(59,130,246,0.3);">
                    ${text}
                </div>
            </div>
        `;
        this.messages.appendChild(msgDiv);
        this.scrollToBottom();
    }

    formatContent(text) {
        if (!text) return '';
        // Convert markdown bold **text** to <strong>
        let html = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        // Convert newlines to <br>
        html = html.replace(/\n/g, '<br>');
        return html;
    }

    clearMessages() {
        this.messages.innerHTML = `
            <div class="welcome-message">
                <div class="welcome-avatar">🤖</div>
                <h3>Welcome to SmartShop Support!</h3>
                <p>Start chatting below. I can help with orders, returns, products & more.</p>
            </div>
        `;
    }

    toggleChat() {
        this.isOpen = !this.isOpen;
        this.widget.classList.toggle('open', this.isOpen);
        if (this.isOpen) {
            this.unreadBadge.style.display = 'none';
            this.input.focus();
            this.scrollToBottom();
        }
    }

    scrollToBottom() {
        requestAnimationFrame(() => {
            this.messages.scrollTop = this.messages.scrollHeight;
        });
    }

    highlightStars(rating) {
        document.querySelectorAll('.star').forEach(star => {
            const val = parseInt(star.dataset.rating);
            star.classList.toggle('active', val <= rating);
        });
    }

    updateStars() {
        this.highlightStars(this.selectedRating);
    }

    submitRating() {
        if (this.selectedRating > 0 && this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({
                type: 'rating',
                rating: this.selectedRating,
            }));
        }
    }

    startNewChat() {
        if (this.ws) {
            this.ws.close();
        }
        this.clearMessages();
        if (this.customerId) {
            this.connectCustomer(this.customerId);
        }
    }
}

// Initialize chat when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.smartChat = new SmartChat();
});
