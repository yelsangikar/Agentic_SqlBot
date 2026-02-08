document.addEventListener('DOMContentLoaded', () => {
    const queryForm = document.getElementById('query-form');
    const queryInput = document.getElementById('query-input');
    const chatContainer = document.getElementById('chat-container');
    const reasoningTracker = document.getElementById('reasoning-tracker');
    const recentSearchesList = document.getElementById('recent-searches');

    // Dashboard Elements
    const btnDashboard = document.getElementById('btn-dashboard');
    const btnClearHistory = document.getElementById('btn-clear-history');
    const dashboardModal = document.getElementById('dashboard-modal');
    const btnCloseDashboard = document.getElementById('modal-close-btn');
    const handleCloseDashboard = document.getElementById('close-dashboard-handle');
    const dashboardRows = document.getElementById('dashboard-rows');
    const totalTokensDisplay = document.getElementById('total-tokens-display');
    const totalCostDisplay = document.getElementById('total-cost-display');

    // Persistence
    let recentSearches = JSON.parse(localStorage.getItem('recentSearches') || '[]');
    let chatHistory = JSON.parse(localStorage.getItem('chatHistory') || '[]');

    // Initial Load
    updateRecentSearches();
    loadChatHistory();

    // Event Listeners
    queryForm.addEventListener('submit', handleQuerySubmit);
    if (btnDashboard) btnDashboard.addEventListener('click', () => toggleDashboard(true));
    if (btnClearHistory) btnClearHistory.addEventListener('click', clearHistory);
    if (btnCloseDashboard) btnCloseDashboard.addEventListener('click', () => toggleDashboard(false));
    if (handleCloseDashboard) handleCloseDashboard.addEventListener('click', () => toggleDashboard(false));

    // Close modal on click outside
    dashboardModal.addEventListener('click', (e) => {
        if (e.target === dashboardModal) toggleDashboard(false);
    });

    async function handleQuerySubmit(e) {
        e.preventDefault();
        const question = queryInput.value.trim();
        if (!question) return;

        addMessage(question, 'user');
        saveToHistory(question, 'user');

        queryInput.value = '';
        const welcome = document.querySelector('.welcome-message');
        if (welcome) welcome.style.display = 'none';

        addToRecentSearches(question);
        startReasoning();

        try {
            const response = await fetch('/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ question })
            });

            if (!response.ok) throw new Error('Query failed');
            const data = await response.json();

            completeReasoning();
            addMessage(data.answer, 'ai', data.metrics);
            saveToHistory(data.answer, 'ai', data.metrics, question);

        } catch (error) {
            console.error(error);
            completeReasoning(true);
            addMessage("I'm sorry, I encountered an error while processing your request.", 'ai');
        }
    }

    // --- Core Chat Functions ---

    function addMessage(text, role, metrics = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        const bubble = document.createElement('div');
        bubble.className = 'message-bubble';

        if (role === 'ai') {
            bubble.innerHTML = formatMarkdown(text);
            if (metrics) bubble.appendChild(createMetricsElement(metrics));
        } else {
            bubble.textContent = text;
        }

        messageDiv.appendChild(bubble);
        chatContainer.appendChild(messageDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    function createMetricsElement(metrics) {
        const metricsDiv = document.createElement('div');
        metricsDiv.className = 'message-metrics';

        const toggleBtn = document.createElement('button');
        toggleBtn.className = 'metrics-toggle';
        toggleBtn.innerHTML = `
            <svg viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="2" fill="none">
                <path d="M12 20V10M18 20V4M6 20v-4" />
            </svg> View Stats`;

        const detailsDiv = document.createElement('div');
        detailsDiv.className = 'metrics-details';
        detailsDiv.style.display = 'none';
        detailsDiv.innerHTML = `
            <div class="metric-item"><span class="metric-label">Latency</span><span class="metric-value">${metrics.latency_seconds.toFixed(2)}s</span></div>
            <div class="metric-item"><span class="metric-label">Tokens</span><span class="metric-value">${metrics.total_tokens}</span></div>
            <div class="metric-item"><span class="metric-label">Cost</span><span class="metric-value">$${metrics.total_cost.toFixed(5)}</span></div>
        `;

        toggleBtn.addEventListener('click', () => {
            const isHidden = detailsDiv.style.display === 'none';
            detailsDiv.style.display = isHidden ? 'flex' : 'none';
            toggleBtn.classList.toggle('active', isHidden);
        });

        metricsDiv.appendChild(toggleBtn);
        metricsDiv.appendChild(detailsDiv);
        return metricsDiv;
    }

    // --- Persistence Functions ---

    function saveToHistory(text, role, metrics = null, linkedQuery = null) {
        const entry = {
            id: Date.now(),
            text,
            role,
            metrics,
            linkedQuery, // For AI messages, what query they answered (useful for dashboard)
            timestamp: new Date().toISOString()
        };
        chatHistory.push(entry);
        localStorage.setItem('chatHistory', JSON.stringify(chatHistory));
    }

    function loadChatHistory() {
        if (chatHistory.length > 0) {
            const welcome = document.querySelector('.welcome-message');
            if (welcome) welcome.style.display = 'none';

            chatHistory.forEach(msg => {
                addMessage(msg.text, msg.role, msg.metrics);
            });
        }
    }

    function clearHistory() {
        if (confirm("Are you sure you want to clear all chat history and metrics?")) {
            localStorage.removeItem('chatHistory');
            localStorage.removeItem('recentSearches');
            location.reload();
        }
    }

    // --- Dashboard Functions ---

    function toggleDashboard(show) {
        if (show) {
            renderDashboard();
            dashboardModal.classList.remove('hidden');
        } else {
            dashboardModal.classList.add('hidden');
        }
    }

    function renderDashboard() {
        dashboardRows.innerHTML = '';
        let totalTokens = 0;
        let totalCost = 0;

        // Filter for AI messages that have metrics AND a linked query
        const metricEntries = chatHistory.filter(m => m.role === 'ai' && m.metrics);

        metricEntries.slice().reverse().forEach(entry => {
            totalTokens += entry.metrics.total_tokens || 0;
            totalCost += entry.metrics.total_cost || 0;

            const row = document.createElement('div');
            // Tailwind classes from Stitch
            row.className = 'grid grid-cols-12 items-center gap-2 py-4 border-b border-white/5 group hover:bg-white/5 transition-colors px-2 rounded-lg';

            // Latency Color Logic
            const lat = entry.metrics.latency_seconds;
            let latColorClass = "bg-emerald-500/20 text-emerald-400 border-emerald-500/20";
            if (lat > 2) latColorClass = "bg-red-500/20 text-red-400 border-red-500/20";
            else if (lat > 1) latColorClass = "bg-amber-500/20 text-amber-400 border-amber-500/20";

            // Time ago
            const timeAgo = getTimeAgo(new Date(entry.timestamp));

            row.innerHTML = `
                <div class="col-span-6 overflow-hidden">
                    <p class="text-sm font-medium text-white truncate group-hover:text-[#590df2] transition-colors" title="${entry.linkedQuery || 'Unknown Query'}">
                        ${entry.linkedQuery || 'Unknown Query'}
                    </p>
                    <p class="text-[10px] text-white/40 font-mono mt-0.5">${timeAgo} • ${entry.metrics.total_tokens} tokens</p>
                </div>
                <div class="col-span-3 flex justify-center">
                    <span class="inline-flex items-center px-2 py-1 rounded text-[10px] font-bold border ${latColorClass}">
                        ${lat.toFixed(2)}s
                    </span>
                </div>
                <div class="col-span-3 text-right">
                    <span class="font-mono text-sm font-semibold">$${entry.metrics.total_cost.toFixed(5)}</span>
                </div>
            `;
            dashboardRows.appendChild(row);
        });

        totalTokensDisplay.textContent = totalTokens.toLocaleString();
        totalCostDisplay.textContent = `$${totalCost.toFixed(4)}`;
    }

    function getTimeAgo(date) {
        const seconds = Math.floor((new Date() - date) / 1000);
        if (seconds < 60) return `${seconds}s ago`;
        const minutes = Math.floor(seconds / 60);
        if (minutes < 60) return `${minutes}m ago`;
        const hours = Math.floor(minutes / 60);
        if (hours < 24) return `${hours}h ago`;
        return `${Math.floor(hours / 24)}d ago`;
    }

    // --- Helpers (Reasoning, Recent Searches, Markdown) ---
    // (Kept similar to previous, just ensuring they exist)

    function startReasoning() {
        reasoningTracker.classList.add('active');
        const steps = reasoningTracker.querySelectorAll('.step');
        steps.forEach(s => s.classList.remove('active', 'done'));
        let currentStep = 0;
        const interval = setInterval(() => {
            if (currentStep > 0) steps[currentStep - 1].classList.replace('active', 'done');
            if (currentStep < steps.length) {
                steps[currentStep].classList.add('active');
                currentStep++;
            } else {
                clearInterval(interval);
            }
        }, 1500);
        queryForm.dataset.reasoningInterval = interval;
    }

    function completeReasoning(isError = false) {
        clearInterval(queryForm.dataset.reasoningInterval);
        const steps = reasoningTracker.querySelectorAll('.step');
        steps.forEach(s => {
            s.classList.remove('active');
            if (!isError) s.classList.add('done');
        });
        setTimeout(() => {
            reasoningTracker.classList.remove('active');
        }, 2000);
    }

    function addToRecentSearches(query) {
        recentSearches = [query, ...recentSearches.filter(q => q !== query)].slice(0, 5);
        localStorage.setItem('recentSearches', JSON.stringify(recentSearches));
        updateRecentSearches();
    }

    function updateRecentSearches() {
        recentSearchesList.innerHTML = '';
        recentSearches.forEach(query => {
            const li = document.createElement('li');
            li.textContent = query;
            li.addEventListener('click', () => {
                queryInput.value = query;
                queryForm.dispatchEvent(new Event('submit'));
            });
            recentSearchesList.appendChild(li);
        });
    }

    function formatMarkdown(text) {
        // Simplified markdown formatter for brevity 
        let normalizedText = text.replace(/([^\n])\s+([-*])\s+/g, '$1\n$2 ');
        let html = normalizedText.replace(/\*\*([^\*]+)\*\*/g, '<strong>$1</strong>');
        html = html.replace(/!\[([^\]]*)\]\(([^\)]+)\)/g, (match, alt, url) => {
            let finalUrl = url.trim();
            if (finalUrl.startsWith('chart_') && !finalUrl.includes('/')) finalUrl = `/static/charts/${finalUrl}`;
            return `<div class="generated-chart-wrapper"><img src="${finalUrl}" alt="${alt}" class="generated-chart"><p class="chart-caption">${alt}</p></div>`;
        });
        const lines = html.split('\n');
        let processedLines = [];
        let inTable = false, tableRows = [], inList = false;
        lines.forEach((line) => {
            const trimmed = line.trim();
            if (!trimmed) return;
            if (trimmed.startsWith('|') && (trimmed.endsWith('|') || trimmed.includes('|'))) {
                inTable = true;
                if (trimmed.match(/^[|\s:-]+$/)) return;
                tableRows.push(trimmed.split('|').filter(c => c.trim() !== '').map(c => c.trim()));
                return;
            } else if (inTable && tableRows.length > 0) {
                let tableHtml = '<div class="data-table-container"><table class="data-table">';
                tableRows.forEach((row, rx) => {
                    const tag = rx === 0 ? 'th' : 'td';
                    tableHtml += `<tr>${row.map(c => `<${tag}>${c}</${tag}>`).join('')}</tr>`;
                });
                tableHtml += '</table></div>';
                processedLines.push(tableHtml);
                tableRows = [];
                inTable = false;
            }
            if (trimmed.startsWith('* ') || trimmed.startsWith('- ')) {
                if (!inList) { inList = true; processedLines.push('<ul class="data-list">'); }
                processedLines.push(`<li>${trimmed.replace(/^[-*]\s+/, '')}</li>`);
                return;
            } else if (inList) { inList = false; processedLines.push('</ul>'); }
            processedLines.push(line);
        });
        if (inTable && tableRows.length > 0) {
            let tableHtml = '<div class="data-table-container"><table class="data-table">';
            tableRows.forEach((row, rx) => {
                const tag = rx === 0 ? 'th' : 'td';
                tableHtml += `<tr>${row.map(c => `<${tag}>${c}</${tag}>`).join('')}</tr>`;
            });
            tableHtml += '</table></div>';
            processedLines.push(tableHtml);
        }
        if (inList) processedLines.push('</ul>');
        return processedLines.join('<br>'); // Simple line break for now
    }
});
