const open = () => chrome.tabs.create({ url: chrome.runtime.getURL('page.html') });
chrome.runtime.onInstalled.addListener(open);
chrome.action.onClicked.addListener(open);
