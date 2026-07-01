/**
 * 智能客服 - 前端交互
 */

// 生成用户ID（基于浏览器指纹简化版）
const userId = 'web_' + Math.random().toString(36).substr(2, 9);
let sessionId = null;

const messagesEl = document.getElementById('messages');
const msgInput = document.getElementById('msgInput');
const sendBtn = document.getElementById('sendBtn');
const quickActions = document.getElementById('quickActions');

// 发送消息
async function sendMessage() {
    const text = msgInput.value.trim();
    if (!text) return;

    // 清除快捷入口
    if (quickActions.style.display !== 'none') {
        quickActions.style.display = 'none';
    }

    // 显示用户消息
    appendMessage('user', text);
    msgInput.value = '';
    sendBtn.disabled = true;

    // 显示打字动画
    const typingEl = showTyping();

    try {
        const resp = await fetch('/api/chat/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_id: userId,
                message: text,
                channel: 'web',
            }),
        });

        if (!resp.ok) throw new Error('请求失败');

        const data = await resp.json();
        sessionId = data.session_id;

        // 移除打字动画
        typingEl.remove();

        // 显示回复
        appendMessage('bot', data.reply, {
            fromKnowledge: data.from_knowledge,
        });

        // 转人工提示
        if (data.suggest_handoff) {
            appendMessage('system', '💡 如果问题未解决，回复「转人工」接入人工客服');
        }

    } catch (err) {
        typingEl.remove();
        appendMessage('bot', '抱歉，网络异常，请稍后再试 😅');
    } finally {
        sendBtn.disabled = false;
        msgInput.focus();
    }
}

// 快捷发送
function quickSend(text) {
    msgInput.value = text;
    sendMessage();
}

// 添加消息到界面
function appendMessage(type, content, meta = {}) {
    const div = document.createElement('div');
    div.className = `message ${type}`;

    const now = new Date();
    const time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`;

    if (type === 'system') {
        div.innerHTML = `
            <div class="message-content" style="background:#fff3cd;color:#856404;text-align:center;font-size:12px;">
                ${content}
            </div>`;
    } else {
        const badge = meta.fromKnowledge ? '<span style="font-size:11px;opacity:0.7">📚 知识库</span>' : '';
        div.innerHTML = `
            <div class="message-content">${formatContent(content)}</div>
            <div class="message-time">${time} ${badge}</div>`;
    }

    messagesEl.appendChild(div);
    scrollToBottom();
}

// 格式化内容（简单 Markdown 支持）
function formatContent(text) {
    return text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n/g, '<br>');
}

// 打字动画
function showTyping() {
    const div = document.createElement('div');
    div.className = 'message bot';
    div.innerHTML = `
        <div class="typing-indicator">
            <span></span><span></span><span></span>
        </div>`;
    messagesEl.appendChild(div);
    scrollToBottom();
    return div;
}

// 滚动到底部
function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

// 结束会话
async function endSession() {
    if (sessionId) {
        await fetch(`/api/chat/end/${sessionId}`, { method: 'POST' });
    }
    sessionId = null;
    messagesEl.innerHTML = `
        <div class="message bot">
            <div class="message-content">会话已结束。刷新页面开始新对话 👋</div>
        </div>`;
}

// Enter 发送
msgInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// 自动聚焦
msgInput.focus();
