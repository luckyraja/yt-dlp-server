// YT-DLP + Torrent Bookmarklet for iOS Safari
// Sends current page URL, torrent file links, or magnet links to server for download

// This version:
// 1. If current URL is a magnet link, uses it
// 2. If current URL is a .torrent download URL, downloads it with browser cookies and uploads to server
// 3. Scans page for empornium.sx torrent download links
// 4. Scans page for magnet links
// 5. Falls back to current page URL (for video sites)
// 6. Shows user confirmation with detected link type
// 7. Uses XMLHttpRequest for better authentication support

// =============================================================
// WORKING VERSION (XHR with cookie authentication for empornium):
// =============================================================

javascript:(function(){var url=location.href;var type='page';var isTorrentFile=false;if(url.startsWith('magnet:')){type='magnet';}else if(url.includes('action=download')||url.endsWith('.torrent')){type='torrent';isTorrentFile=true;}else{var torrentLink=document.querySelector('a[title="Download Torrent"], a[title="Download"], a[href*="action=download"]');if(torrentLink){url=torrentLink.href;type='torrent';isTorrentFile=true;}else{var magnetLink=document.querySelector('a[href^="magnet:"]');if(magnetLink){url=magnetLink.href;type='magnet';}}}var shortUrl=url.length>80?url.substring(0,77)+'...':url;if(!confirm('Send '+type+' to server?\n\n'+shortUrl)){return;}if(isTorrentFile){var xhr=new XMLHttpRequest();xhr.open('GET',url,true);xhr.responseType='arraybuffer';xhr.withCredentials=true;xhr.onload=function(){if(xhr.status===200){var bytes=new Uint8Array(xhr.response);var binary='';for(var i=0;i<bytes.byteLength;i++){binary+=String.fromCharCode(bytes[i]);}var b64=btoa(binary);var filename=url.split('/').pop().split('?')[0]||'torrent.torrent';var xhr2=new XMLHttpRequest();xhr2.open('POST','http://192.168.1.22:8888/download',true);xhr2.setRequestHeader('Content-Type','application/json');xhr2.onload=function(){if(xhr2.status===200){var data=JSON.parse(xhr2.responseText);if(data.status==='started'){alert('✓ Torrent added: '+data.title);}else{alert('✗ Error: '+data.message);}}else{alert('✗ Server error: '+xhr2.status);}};xhr2.onerror=function(){alert('✗ Failed to connect to server');};var src=window.location.href.includes('empornium')?'empornium':'other';xhr2.send(JSON.stringify({torrent_content:b64,filename:filename,source:src}));}else{alert('✗ Failed to download: '+xhr.status);}};xhr.onerror=function(){alert('✗ Network error downloading torrent');};xhr.send();}else{window.open('http://192.168.1.22:8888/download?url='+encodeURIComponent(url));}})();

// =============================================================
// FOR iOS SAFARI - COPY THE LINE ABOVE STARTING WITH "javascript:"
// =============================================================

// =============================================================
// MAC VERSION (localhost):
// =============================================================

javascript:(function(){var url=location.href;var type='page';var isTorrentFile=false;if(url.startsWith('magnet:')){type='magnet';}else if(url.includes('action=download')||url.endsWith('.torrent')){type='torrent';isTorrentFile=true;}else{var torrentLink=document.querySelector('a[title="Download Torrent"], a[title="Download"], a[href*="action=download"]');if(torrentLink){url=torrentLink.href;type='torrent';isTorrentFile=true;}else{var magnetLink=document.querySelector('a[href^="magnet:"]');if(magnetLink){url=magnetLink.href;type='magnet';}}}var shortUrl=url.length>80?url.substring(0,77)+'...':url;if(!confirm('Send '+type+' to server?\n\n'+shortUrl)){return;}if(isTorrentFile){var xhr=new XMLHttpRequest();xhr.open('GET',url,true);xhr.responseType='arraybuffer';xhr.withCredentials=true;xhr.onload=function(){if(xhr.status===200){var bytes=new Uint8Array(xhr.response);var binary='';for(var i=0;i<bytes.byteLength;i++){binary+=String.fromCharCode(bytes[i]);}var b64=btoa(binary);var filename=url.split('/').pop().split('?')[0]||'torrent.torrent';var xhr2=new XMLHttpRequest();xhr2.open('POST','http://localhost:8888/download',true);xhr2.setRequestHeader('Content-Type','application/json');xhr2.onload=function(){if(xhr2.status===200){var data=JSON.parse(xhr2.responseText);if(data.status==='started'){alert('✓ Torrent added: '+data.title);}else{alert('✗ Error: '+data.message);}}else{alert('✗ Server error: '+xhr2.status);}};xhr2.onerror=function(){alert('✗ Failed to connect to server');};var src=window.location.href.includes('empornium')?'empornium':'other';xhr2.send(JSON.stringify({torrent_content:b64,filename:filename,source:src}));}else{alert('✗ Failed to download: '+xhr.status);}};xhr.onerror=function(){alert('✗ Network error downloading torrent');};xhr.send();}else{window.open('http://localhost:8888/download?url='+encodeURIComponent(url));}})();


// =============================================================
// HOW TO INSTALL:
// =============================================================
// 1. Copy the entire line starting with "javascript:" (the first one for iOS, second for Mac)
// 2. In Safari/Firefox, create a new bookmark
// 3. Edit the bookmark
// 4. Replace the URL with the copied javascript: line
// 5. Name it "Download to Server" or similar
// 6. Save
// 7. When on empornium.sx or video sites, click the bookmark to download

// =============================================================
// WHAT IT DOES:
// =============================================================
// - Detects empornium.sx torrent download links and downloads them with your browser's cookies
// - Uploads the .torrent file to your server
// - Server adds to Transmission
// - Also works with magnet links and video URLs
// - Shows confirmation before sending
// - Shows success/error alerts
