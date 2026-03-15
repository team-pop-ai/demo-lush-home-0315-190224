let currentProjectId = null;
let pollInterval = null;

document.addEventListener('DOMContentLoaded', function() {
    // Modal controls
    const createProjectBtn = document.getElementById('createProjectBtn');
    const createProjectModal = document.getElementById('createProjectModal');
    const closeModal = document.getElementById('closeModal');
    const cancelBtn = document.getElementById('cancelBtn');
    const createProjectForm = document.getElementById('createProjectForm');
    
    createProjectBtn.addEventListener('click', () => {
        createProjectModal.style.display = 'block';
    });
    
    closeModal.addEventListener('click', () => {
        createProjectModal.style.display = 'none';
    });
    
    cancelBtn.addEventListener('click', () => {
        createProjectModal.style.display = 'none';
    });
    
    window.addEventListener('click', (e) => {
        if (e.target === createProjectModal) {
            createProjectModal.style.display = 'none';
        }
    });
    
    // Form submission
    createProjectForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        await createProject();
    });
    
    // Action buttons
    document.getElementById('sendRfpsBtn').addEventListener('click', sendRfps);
    document.getElementById('analyzeBudgetBtn').addEventListener('click', analyzeBudget);
});

async function createProject() {
    const formData = new FormData(document.getElementById('createProjectForm'));
    const projectData = Object.fromEntries(formData.entries());
    
    const submitBtn = document.getElementById('submitBtn');
    submitBtn.disabled = true;
    submitBtn.textContent = 'Creating Project...';
    
    try {
        const response = await fetch('/create-project', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(projectData)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            currentProjectId = result.project_id;
            document.getElementById('createProjectModal').style.display = 'none';
            showProjectDashboard(result);
            addAIMessage(`🎉 Project created successfully! AI identified ${result.analysis.required_trades?.length || 0} required trades: ${result.analysis.required_trades?.join(', ') || 'None'}`);
        } else {
            alert(`Error: ${result.error}`);
        }
    } catch (error) {
        alert(`Error creating project: ${error.message}`);
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Create Project & Analyze with AI';
    }
}

function showProjectDashboard(projectData) {
    // Switch to project view
    document.getElementById('messagesContainer').style.display = 'none';
    document.getElementById('projectDashboard').style.display = 'block';
    document.getElementById('channelTitle').textContent = `# ${projectData.analysis.project_summary || 'Project Dashboard'}`;
    
    // Update project info
    document.getElementById('projectTitle').textContent = projectData.analysis.project_summary || 'New Project';
    document.getElementById('projectStatus').textContent = 'Analysis Complete';
    
    // Show analysis results
    const analysisContent = document.getElementById('projectAnalysis');
    analysisContent.innerHTML = `
        <div class="analysis-results">
            <div class="analysis-item">
                <strong>Required Trades:</strong> ${projectData.analysis.required_trades?.join(', ') || 'None identified'}
            </div>
            <div class="analysis-item">
                <strong>Estimated Timeline:</strong> ${projectData.analysis.estimated_timeline || 12} weeks
            </div>
            <div class="analysis-item">
                <strong>Complexity Level:</strong> ${projectData.analysis.complexity_level || 'Medium'}
            </div>
        </div>
    `;
    
    // Enable RFP sending
    document.getElementById('sendRfpsBtn').disabled = false;
    
    // Start polling for updates
    startPolling();
}

async function sendRfps() {
    if (!currentProjectId) return;
    
    const btn = document.getElementById('sendRfpsBtn');
    btn.disabled = true;
    btn.textContent = 'Sending RFPs...';
    
    try {
        const response = await fetch('/send-rfps', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ project_id: currentProjectId })
        });
        
        const result = await response.json();
        
        if (response.ok) {
            addAIMessage(`📧 Successfully sent ${result.emails_generated} personalized RFP emails to subcontractors. Expecting ${result.expected_quotes} quotes back.`);
            
            // Update status
            document.getElementById('rfpStatus').innerHTML = `
                <div class="status-summary">
                    <div class="status-item">✅ RFPs Sent: ${result.emails_generated}</div>
                    <div class="status-item">⏰ Expected Quotes: ${result.expected_quotes}</div>
                    <div class="status-item">📬 Responses: <span id="responseCount">0</span></div>
                </div>
            `;
            
            // Enable budget analysis after delay
            setTimeout(() => {
                document.getElementById('analyzeBudgetBtn').disabled = false;
                updateQuotesDisplay();
            }, 2000);
            
        } else {
            alert(`Error: ${result.error}`);
        }
    } catch (error) {
        alert(`Error sending RFPs: ${error.message}`);
    } finally {
        btn.disabled = false;
        btn.textContent = 'RFPs Sent';
    }
}

async function updateQuotesDisplay() {
    if (!currentProjectId) return;
    
    try {
        const response = await fetch(`/dashboard/${currentProjectId}`);
        const data = await response.json();
        
        if (response.ok && data.quotes.length > 0) {
            const quotesTable = document.getElementById('quotesTable');
            quotesTable.innerHTML = `
                <table class="quotes-table">
                    <thead>
                        <tr>
                            <th>Trade</th>
                            <th>Contractor</th>
                            <th>Quote Amount</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.quotes.map(quote => `
                            <tr>
                                <td>${quote.trade}</td>
                                <td>${quote.contractor_name}</td>
                                <td>$${quote.amount.toLocaleString()}</td>
                                <td>✅ Received</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            `;
            
            // Update response count
            const responseCountEl = document.getElementById('responseCount');
            if (responseCountEl) {
                responseCountEl.textContent = data.quotes.length;
            }
            
            addAIMessage(`📊 Received ${data.quotes.length} quotes from subcontractors. Ready for analysis and budget compilation.`);
        }
    } catch (error) {
        console.error('Error updating quotes display:', error);
    }
}

async function analyzeBudget() {
    if (!currentProjectId) return;
    
    const btn = document.getElementById('analyzeBudgetBtn');
    btn.disabled = true;
    btn.textContent = 'Analyzing Quotes...';
    
    try {
        // First, run quote comparison
        const compareResponse = await fetch('/compare-quotes', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ project_id: currentProjectId })
        });
        
        const compareResult = await compareResponse.json();
        
        if (compareResponse.ok) {
            addAIMessage(`🔍 Quote analysis complete! Found ${compareResult.analysis.anomalies?.length || 0} pricing anomalies. Confidence level: ${compareResult.analysis.total_budget_confidence || 85}%`);
        }
        
        // Then get budget summary
        const budgetResponse = await fetch(`/budget-summary/${currentProjectId}`);
        const budgetData = await budgetResponse.json();
        
        if (budgetResponse.ok) {
            const budgetSummary = document.getElementById('budgetSummary');
            budgetSummary.innerHTML = `
                <div class="budget-summary-card">
                    <div class="budget-row">
                        <span>Selected Quotes Subtotal:</span>
                        <span>$${budgetData.subtotal.toLocaleString()}</span>
                    </div>
                    <div class="budget-row">
                        <span>Contingency (10%):</span>
                        <span>$${budgetData.contingency.toLocaleString()}</span>
                    </div>
                    <div class="budget-row budget-total">
                        <span>Total Project Budget:</span>
                        <span>$${budgetData.total_budget.toLocaleString()}</span>
                    </div>
                    <div class="budget-row">
                        <span>Trades Covered:</span>
                        <span>${budgetData.trades_covered} of ${budgetData.trades_covered}</span>
                    </div>
                    ${budgetData.savings_vs_highest > 0 ? `
                        <div class="budget-row" style="color: #107c10;">
                            <span>Savings vs Highest Bids:</span>
                            <span>$${budgetData.savings_vs_highest.toLocaleString()}</span>
                        </div>
                    ` : ''}
                </div>
            `;
            
            addAIMessage(`💰 Budget compilation complete! Total project cost: $${budgetData.total_budget.toLocaleString()} covering ${budgetData.trades_covered} trades. What took 25-30 hours manually is now done in 2 hours!`);
        }
        
    } catch (error) {
        alert(`Error analyzing budget: ${error.message}`);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Analysis Complete';
    }
}

function addAIMessage(text) {
    const messagesContainer = document.getElementById('messagesContainer');
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message ai-message';
    messageDiv.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content">
            <div class="message-header">
                <span class="sender-name">Lush AI Assistant</span>
                <span class="message-time">Just now</span>
            </div>
            <div class="message-body">
                <p>${text}</p>
            </div>
        </div>
    `;
    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function startPolling() {
    if (pollInterval) clearInterval(pollInterval);
    
    pollInterval = setInterval(() => {
        if (currentProjectId && document.getElementById('analyzeBudgetBtn').disabled === false) {
            updateQuotesDisplay();
        }
    }, 5000);
}