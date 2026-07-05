// Email priority system content script placeholder
console.log("Email Priority AI Extension Loaded");

// Listen for messages from the popup script
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    // Check if the request is for analysis
    if (request.action === "ping") {
        // Send confirmation response back to popup
        sendResponse({ status: "alive" });
    }
});
