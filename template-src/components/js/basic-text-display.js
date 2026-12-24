// Basic Text Display
function updateDisplay(metadata) {
    if (metadata.title) {
        $("#title").text(metadata.title);
        $("#artist").text(metadata.artist || '');
    } else {
        $("#title").text('');
        $("#artist").text('');
    }
}