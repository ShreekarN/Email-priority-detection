document.getElementById('analyzeBtn').addEventListener('click', async () => {
    // Query active tab in the browser
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

    // Execute script to extract email text content
    chrome.scripting.executeScript({
        target: { tabId: tab.id },
        function: getEmailText
    }, async (results) => {
        // Handle results from the text extraction script
        if (results && results[0].result) {
            // Send email text to flask backend api
            const response = await fetch('http://localhost:5000/predict', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: results[0].result })
            });
            // Parse json response from the server
            const data = await response.json();
            // Update extension ui with prediction results
            displayResult(data);
        }
    });
});

// Extract text content from the email body
function getEmailText() {
    // Select the main email body container element
    const body = document.querySelector('.ii.gt') || document.body;
    // Return inner text for priority classification analysis
    return body.innerText;
}

// Update the user interface with results
function displayResult(data) {
    // Show the result card in popup view
    const card = document.getElementById('resultCard');
    card.classList.remove('hidden');

    // Set priority text and color based on label
    const label = document.getElementById('priorityLabel');
    const priorities = ['Low Priority', 'Medium Priority', 'High Priority'];
    label.innerText = priorities[data.priority];
    label.className = `priority-badge priority-${data.priority}`;

    // Format confidence score as a percentage value
    document.getElementById('confidence').innerText = `${(data.confidence * 100).toFixed(1)}%`;
    // Show explanation provided by the hybrid system
    document.getElementById('reason').innerText = data.explanation;
}
