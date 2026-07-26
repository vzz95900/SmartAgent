/**
 * SmartShop Admin Dashboard — Data fetching, canvas charts, ticket management.
 * Pure vanilla JS with Canvas API (no Chart.js dependency).
 */

class AdminDashboard {
    constructor() {
        this.refreshInterval = 30; // seconds
        this.timer = this.refreshInterval;

        this.init();
    }

    async init() {
        // Navigation
        document.querySelectorAll('.nav-item[data-section]').forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                this.switchSection(item.dataset.section);
            });
        });

        // Refresh button
        document.getElementById('btn-refresh').addEventListener('click', () => this.refreshAll());

        // Filters
        document.getElementById('ticket-filter').addEventListener('change', (e) => {
            this.loadAllTickets(e.target.value);
        });

        document.getElementById('convo-filter').addEventListener('change', (e) => {
            this.loadAllConversations(e.target.value);
        });

        // Modal close
        document.getElementById('modal-close').addEventListener('click', () => {
            document.getElementById('convo-modal').style.display = 'none';
        });

        document.getElementById('convo-modal').addEventListener('click', (e) => {
            if (e.target.id === 'convo-modal') {
                e.target.style.display = 'none';
            }
        });

        // Initial load
        await this.refreshAll();

        // Auto-refresh timer
        this.startAutoRefresh();
    }

    switchSection(section) {
        document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
        document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));

        document.getElementById(`section-${section}`).classList.add('active');
        document.querySelector(`[data-section="${section}"]`).classList.add('active');

        const titles = {
            overview: ['Dashboard Overview', 'Real-time analytics and monitoring'],
            tickets: ['Escalation Tickets', 'Manage and assign support tickets'],
            conversations: ['Conversation History', 'View all customer conversations'],
        };
        const [title, subtitle] = titles[section] || ['Dashboard', ''];
        document.getElementById('page-title').textContent = title;
        document.getElementById('page-subtitle').textContent = subtitle;

        // Load section-specific data
        if (section === 'tickets') this.loadAllTickets();
        if (section === 'conversations') this.loadAllConversations();
    }

    async refreshAll() {
        this.timer = this.refreshInterval;
        try {
            await Promise.all([
                this.loadStats(),
                this.loadIntentChart(),
                this.loadResolutionChart(),
                this.loadTickets(),
                this.loadRecentConversations(),
            ]);
            document.getElementById('last-updated').textContent =
                `Last updated: ${new Date().toLocaleTimeString()}`;
        } catch (err) {
            console.error('Refresh failed:', err);
        }
    }

    startAutoRefresh() {
        setInterval(() => {
            this.timer--;
            document.getElementById('refresh-timer').textContent = this.timer;
            if (this.timer <= 0) {
                this.refreshAll();
            }
        }, 1000);
    }

    // ─── Stats ───

    async loadStats() {
        try {
            const res = await fetch('/api/admin/stats');
            const data = await res.json();

            this.animateValue('val-conversations', data.total_conversations);
            this.animateValue('val-resolution', data.auto_resolution_rate, '%');
            this.animateValue('val-time', data.avg_resolution_time_minutes);
            this.animateValue('val-satisfaction', data.avg_satisfaction, '/5');
        } catch (err) {
            console.error('Failed to load stats:', err);
        }
    }

    animateValue(elementId, target, suffix = '') {
        const el = document.getElementById(elementId);
        const start = parseFloat(el.textContent) || 0;
        const end = parseFloat(target) || 0;
        const duration = 600;
        const startTime = performance.now();

        const animate = (currentTime) => {
            const elapsed = currentTime - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3); // easeOutCubic
            const current = start + (end - start) * eased;

            if (Number.isInteger(end)) {
                el.textContent = Math.round(current) + suffix;
            } else {
                el.textContent = current.toFixed(1) + suffix;
            }

            if (progress < 1) requestAnimationFrame(animate);
        };
        requestAnimationFrame(animate);
    }

    // ─── Intent Chart (Donut) ───

    async loadIntentChart() {
        try {
            const res = await fetch('/api/admin/analytics/intents');
            const data = await res.json();
            this.drawDonutChart(data.intents);
        } catch (err) {
            console.error('Failed to load intents:', err);
        }
    }

    drawDonutChart(intents) {
        const canvas = document.getElementById('intent-chart');
        const ctx = canvas.getContext('2d');
        const dpr = window.devicePixelRatio || 1;

        canvas.width = 300 * dpr;
        canvas.height = 300 * dpr;
        canvas.style.width = '300px';
        canvas.style.height = '300px';
        ctx.scale(dpr, dpr);

        const centerX = 150;
        const centerY = 150;
        const outerRadius = 120;
        const innerRadius = 70;

        const colors = {
            order_status: '#3b82f6',
            refund_return: '#ef4444',
            product_question: '#22c55e',
            account_issue: '#f59e0b',
            complaint: '#f97316',
            greeting: '#8b5cf6',
            thanks: '#06b6d4',
            unknown: '#64748b',
        };

        const intentLabels = {
            order_status: 'Order Status',
            refund_return: 'Refund/Return',
            product_question: 'Product Q&A',
            account_issue: 'Account',
            complaint: 'Complaint',
            greeting: 'Greeting',
            thanks: 'Thanks',
            unknown: 'Unknown',
        };

        ctx.clearRect(0, 0, 300, 300);

        const entries = Object.entries(intents);
        if (entries.length === 0) {
            ctx.fillStyle = '#4a5568';
            ctx.font = '14px Inter, sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText('No data yet', centerX, centerY);
            return;
        }

        const total = entries.reduce((sum, [, v]) => sum + v.count, 0);
        let startAngle = -Math.PI / 2;

        entries.forEach(([intent, data]) => {
            const sliceAngle = (data.count / total) * Math.PI * 2;

            ctx.beginPath();
            ctx.arc(centerX, centerY, outerRadius, startAngle, startAngle + sliceAngle);
            ctx.arc(centerX, centerY, innerRadius, startAngle + sliceAngle, startAngle, true);
            ctx.closePath();

            ctx.fillStyle = colors[intent] || '#64748b';
            ctx.fill();

            startAngle += sliceAngle;
        });

        // Center text
        ctx.fillStyle = '#f1f5f9';
        ctx.font = 'bold 24px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(total, centerX, centerY - 8);

        ctx.fillStyle = '#94a3b8';
        ctx.font = '11px Inter, sans-serif';
        ctx.fillText('messages', centerX, centerY + 14);

        // Legend
        const legendEl = document.getElementById('intent-legend');
        legendEl.innerHTML = '';
        entries.forEach(([intent, data]) => {
            const color = colors[intent] || '#64748b';
            const label = intentLabels[intent] || intent;
            legendEl.innerHTML += `
                <div class="legend-item">
                    <span class="legend-dot" style="background:${color}"></span>
                    ${label}: ${data.count} (${data.percentage}%)
                </div>
            `;
        });
    }

    // ─── Resolution Chart (Line) ───

    async loadResolutionChart() {
        try {
            const res = await fetch('/api/admin/analytics/resolution-rate');
            const data = await res.json();
            this.drawLineChart(data.trend);
        } catch (err) {
            console.error('Failed to load resolution data:', err);
        }
    }

    drawLineChart(trend) {
        const canvas = document.getElementById('resolution-chart');
        const ctx = canvas.getContext('2d');
        const dpr = window.devicePixelRatio || 1;

        canvas.width = 500 * dpr;
        canvas.height = 300 * dpr;
        canvas.style.width = '500px';
        canvas.style.height = '300px';
        ctx.scale(dpr, dpr);
        ctx.clearRect(0, 0, 500, 300);

        if (!trend || trend.length === 0) {
            ctx.fillStyle = '#4a5568';
            ctx.font = '14px Inter, sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText('No resolution data yet', 250, 150);
            ctx.fillText('Start chatting to see trends!', 250, 172);
            return;
        }

        const padding = { top: 20, right: 20, bottom: 40, left: 50 };
        const width = 500 - padding.left - padding.right;
        const height = 300 - padding.top - padding.bottom;

        // Find max value
        const maxVal = Math.max(
            ...trend.map(d => Math.max(d.auto_resolved, d.human_resolved, d.escalated)),
            1
        );

        // Grid lines
        ctx.strokeStyle = 'rgba(255,255,255,0.05)';
        ctx.lineWidth = 1;
        for (let i = 0; i <= 4; i++) {
            const y = padding.top + (height / 4) * i;
            ctx.beginPath();
            ctx.moveTo(padding.left, y);
            ctx.lineTo(padding.left + width, y);
            ctx.stroke();

            ctx.fillStyle = '#4a5568';
            ctx.font = '10px Inter, sans-serif';
            ctx.textAlign = 'right';
            ctx.fillText(Math.round(maxVal - (maxVal / 4) * i), padding.left - 8, y + 3);
        }

        // X-axis labels
        trend.forEach((d, i) => {
            const x = padding.left + (width / (trend.length - 1 || 1)) * i;
            ctx.fillStyle = '#4a5568';
            ctx.font = '10px Inter, sans-serif';
            ctx.textAlign = 'center';
            const label = d.date.split('-').slice(1).join('/');
            ctx.fillText(label, x, 300 - 10);
        });

        // Draw lines
        const drawLine = (key, color) => {
            ctx.beginPath();
            ctx.strokeStyle = color;
            ctx.lineWidth = 2.5;
            ctx.lineJoin = 'round';
            ctx.lineCap = 'round';

            trend.forEach((d, i) => {
                const x = padding.left + (width / (trend.length - 1 || 1)) * i;
                const y = padding.top + height - (d[key] / maxVal) * height;
                if (i === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            });
            ctx.stroke();

            // Draw dots
            trend.forEach((d, i) => {
                const x = padding.left + (width / (trend.length - 1 || 1)) * i;
                const y = padding.top + height - (d[key] / maxVal) * height;
                ctx.beginPath();
                ctx.arc(x, y, 4, 0, Math.PI * 2);
                ctx.fillStyle = color;
                ctx.fill();
                ctx.strokeStyle = '#0d0d14';
                ctx.lineWidth = 2;
                ctx.stroke();
            });
        };

        drawLine('auto_resolved', '#22c55e');
        drawLine('human_resolved', '#3b82f6');
        drawLine('escalated', '#ef4444');

        // Legend at top
        const legendItems = [
            { label: 'Auto-Resolved', color: '#22c55e' },
            { label: 'Human-Resolved', color: '#3b82f6' },
            { label: 'Escalated', color: '#ef4444' },
        ];
        let lx = padding.left;
        legendItems.forEach(item => {
            ctx.beginPath();
            ctx.arc(lx + 5, 10, 4, 0, Math.PI * 2);
            ctx.fillStyle = item.color;
            ctx.fill();
            ctx.fillStyle = '#94a3b8';
            ctx.font = '10px Inter, sans-serif';
            ctx.textAlign = 'left';
            ctx.fillText(item.label, lx + 14, 13);
            lx += ctx.measureText(item.label).width + 30;
        });
    }

    // ─── Tickets ───

    async loadTickets() {
        try {
            const res = await fetch('/api/admin/tickets?status=open');
            const data = await res.json();
            this.renderTickets(data.tickets, 'tickets-list', true);
            document.getElementById('ticket-count').textContent = data.total;
        } catch (err) {
            console.error('Failed to load tickets:', err);
        }
    }

    async loadAllTickets(status = '') {
        try {
            const url = status ? `/api/admin/tickets?status=${status}` : '/api/admin/tickets';
            const res = await fetch(url);
            const data = await res.json();
            this.renderTickets(data.tickets, 'all-tickets-list', true);
        } catch (err) {
            console.error('Failed to load tickets:', err);
        }
    }

    renderTickets(tickets, containerId, showActions = false) {
        const container = document.getElementById(containerId);
        if (!tickets || tickets.length === 0) {
            container.innerHTML = '<div class="empty-state">No tickets found</div>';
            return;
        }

        container.innerHTML = tickets.map(t => `
            <div class="ticket-item">
                <span class="priority-badge ${t.priority}">${t.priority}</span>
                <div class="ticket-info">
                    <div class="ticket-summary">${t.summary || t.category || 'No summary'}</div>
                    <div class="ticket-meta">
                        ${t.category} • ${t.status} • ${this.formatDate(t.created_at)}
                        ${t.assigned_to ? ` • Assigned to: ${t.assigned_to}` : ''}
                    </div>
                </div>
                ${showActions && t.status !== 'resolved' ? `
                    <div class="ticket-actions">
                        <button class="btn-small" onclick="dashboard.assignTicket('${t.id}')">Assign</button>
                        <button class="btn-small resolve" onclick="dashboard.resolveTicket('${t.id}')">Resolve</button>
                    </div>
                ` : ''}
            </div>
        `).join('');
    }

    async assignTicket(ticketId) {
        const name = prompt('Assign to agent name:');
        if (!name) return;
        try {
            await fetch(`/api/admin/tickets/${ticketId}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ assigned_to: name }),
            });
            this.refreshAll();
        } catch (err) {
            console.error('Failed to assign ticket:', err);
        }
    }

    async resolveTicket(ticketId) {
        try {
            await fetch(`/api/admin/tickets/${ticketId}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status: 'resolved' }),
            });
            this.refreshAll();
        } catch (err) {
            console.error('Failed to resolve ticket:', err);
        }
    }

    // ─── Conversations ───

    async loadRecentConversations() {
        try {
            const res = await fetch('/api/admin/conversations?limit=10');
            const data = await res.json();
            this.renderConversations(data.conversations, 'conversations-list');
        } catch (err) {
            console.error('Failed to load conversations:', err);
        }
    }

    async loadAllConversations(status = '') {
        try {
            const url = status
                ? `/api/admin/conversations?status=${status}&limit=50`
                : '/api/admin/conversations?limit=50';
            const res = await fetch(url);
            const data = await res.json();
            this.renderConversations(data.conversations, 'all-conversations-list');
        } catch (err) {
            console.error('Failed to load conversations:', err);
        }
    }

    renderConversations(conversations, containerId) {
        const container = document.getElementById(containerId);
        if (!conversations || conversations.length === 0) {
            container.innerHTML = '<div class="empty-state">No conversations found</div>';
            return;
        }

        container.innerHTML = conversations.map(c => {
            const initials = (c.customer_name || '?').split(' ').map(n => n[0]).join('').slice(0, 2);
            return `
                <div class="convo-item" onclick="dashboard.openConversation('${c.id}', '${c.customer_name || 'Customer'}')">
                    <div class="convo-avatar">${initials}</div>
                    <div class="convo-info">
                        <div class="convo-name">${c.customer_name || 'Unknown Customer'}</div>
                        <div class="convo-preview">${c.message_count} messages • ${this.formatDate(c.started_at)}</div>
                    </div>
                    <span class="convo-status ${c.status}">${c.status}</span>
                </div>
            `;
        }).join('');
    }

    async openConversation(conversationId, customerName) {
        try {
            const res = await fetch(`/api/admin/conversations/${conversationId}`);
            const data = await res.json();

            document.getElementById('modal-title').textContent = `Conversation — ${customerName}`;
            const body = document.getElementById('modal-messages');

            if (!data.messages || data.messages.length === 0) {
                body.innerHTML = '<div class="empty-state">No messages in this conversation</div>';
            } else {
                body.innerHTML = data.messages.map(m => `
                    <div class="modal-message ${m.role}">
                        ${m.content}
                        <div class="modal-message-meta">
                            ${m.role} • ${this.formatDate(m.created_at)}
                            ${m.intent ? ` • Intent: ${m.intent}` : ''}
                            ${m.sentiment_score !== null ? ` • Sentiment: ${m.sentiment_score}` : ''}
                        </div>
                    </div>
                `).join('');
            }

            document.getElementById('convo-modal').style.display = 'flex';
        } catch (err) {
            console.error('Failed to load conversation:', err);
        }
    }

    // ─── Helpers ───

    formatDate(isoString) {
        if (!isoString) return '--';
        const d = new Date(isoString);
        const now = new Date();
        const diff = (now - d) / 1000;

        if (diff < 60) return 'Just now';
        if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
        if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
        return d.toLocaleDateString('en-IN', { month: 'short', day: 'numeric' });
    }
}

// Initialize
let dashboard;
document.addEventListener('DOMContentLoaded', () => {
    dashboard = new AdminDashboard();
});
