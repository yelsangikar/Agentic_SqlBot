document.addEventListener('DOMContentLoaded', () => {
    const queryForm = document.getElementById('query-form');
    const queryInput = document.getElementById('query-input');
    const chatContainer = document.getElementById('chat-container');
    const reasoningTracker = document.getElementById('reasoning-tracker');
    const recentSearchesList = document.getElementById('recent-searches');

    let recentSearches = JSON.parse(localStorage.getItem('recentSearches') || '[]');
    updateRecentSearches();

    queryForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const question = queryInput.value.trim();
        if (!question) return;

        // Add user message
        addMessage(question, 'user');
        queryInput.value = '';

        // Hide welcome message if it exists
        const welcome = document.querySelector('.welcome-message');
        if (welcome) welcome.style.display = 'none';

        // Add to recent searches
        addToRecentSearches(question);

        // Start animation/reasoning
        startReasoning();

        try {
            const response = await fetch('/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ question })
            });

            if (!response.ok) throw new Error('Query failed');

            const data = await response.json();

            // End reasoning steps
            completeReasoning();

            // Add AI response
            addMessage(data.answer, 'ai');

        } catch (error) {
            console.error(error);
            completeReasoning(true);
            addMessage("I'm sorry, I encountered an error while processing your request. Please try again.", 'ai');
        }
    });

    function addMessage(text, role) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;

        const bubble = document.createElement('div');
        bubble.className = 'message-bubble';

        if (role === 'ai') {
            const formatted = formatMarkdown(text);
            bubble.innerHTML = formatted;
        } else {
            bubble.textContent = text;
        }

        messageDiv.appendChild(bubble);
        chatContainer.appendChild(messageDiv);

        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    function formatMarkdown(text) {
        // 1. First, normalize bullet points that might be missing newlines
        // This regex looks for patterns like "Text - Item" or "Text * Item" and inserts a newline
        let normalizedText = text.replace(/([^\n])\s+([-*])\s+/g, '$1\n$2 ');

        // 2. Handle Bold: **text**
        let html = normalizedText.replace(/\*\*([^\*]+)\*\*/g, '<strong>$1</strong>');

        // 3. Handle Images: ![Alt Text](URL)
        // Extract images and store them to prevent them from being mangled by line splits
        const images = [];
        html = html.replace(/!\[([^\]]*)\]\(([^\)]+)\)/g, (match, alt, url) => {
            let finalUrl = url.trim();
            if (finalUrl.startsWith('chart_') && !finalUrl.includes('/')) {
                finalUrl = `/static/charts/${finalUrl}`;
            }
            const imgId = `IMG_PLACEHOLDER_${images.length}`;
            images.push(`<div class="generated-chart-wrapper">
                            <img src="${finalUrl}" alt="${alt}" class="generated-chart">
                            <p class="chart-caption">${alt}</p>
                        </div>`);
            return `\n${imgId}\n`;
        });

        // 4. Process line by line for Tables and Lists
        const lines = html.split('\n');
        let processedLines = [];
        let inTable = false;
        let tableRows = [];
        let inList = false;

        lines.forEach((line) => {
            const trimmed = line.trim();
            if (!trimmed) return;

            // Handle Tables
            if (trimmed.startsWith('|') && (trimmed.endsWith('|') || trimmed.includes('|'))) {
                inTable = true;
                if (trimmed.match(/^[|\s:-]+$/)) return;
                const cells = trimmed.split('|').filter(c => c.trim() !== '').map(c => c.trim());
                if (cells.length > 0) tableRows.push(cells);
                return;
            } else if (inTable && tableRows.length > 0) {
                let tableHtml = '<div class="data-table-container"><table class="data-table">';
                tableRows.forEach((row, rowIndex) => {
                    const tag = rowIndex === 0 ? 'th' : 'td';
                    tableHtml += `<tr>${row.map(c => `<${tag}>${c}</${tag}>`).join('')}</tr>`;
                });
                tableHtml += '</table></div>';
                processedLines.push(tableHtml);
                tableRows = [];
                inTable = false;
            }

            // Handle Bullet Points
            if (trimmed.startsWith('* ') || trimmed.startsWith('- ')) {
                if (!inList) {
                    inList = true;
                    processedLines.push('<ul class="data-list">');
                }
                processedLines.push(`<li>${trimmed.replace(/^[-*]\s+/, '')}</li>`);
                return;
            } else if (inList) {
                inList = false;
                processedLines.push('</ul>');
            }

            // Handle Image Placeholders
            if (trimmed.startsWith('IMG_PLACEHOLDER_')) {
                const index = parseInt(trimmed.replace('IMG_PLACEHOLDER_', ''));
                processedLines.push(images[index]);
                return;
            }

            processedLines.push(line);
        });

        // Close any trailing structures
        if (inTable && tableRows.length > 0) {
            let tableHtml = '<div class="data-table-container"><table class="data-table">';
            tableRows.forEach((row, rowIndex) => {
                const tag = rowIndex === 0 ? 'th' : 'td';
                tableHtml += `<tr>${row.map(c => `<${tag}>${c}</${tag}>`).join('')}</tr>`;
            });
            tableHtml += '</table></div>';
            processedLines.push(tableHtml);
        }
        if (inList) processedLines.push('</ul>');

        return processedLines.join('<br>');
    }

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
});
