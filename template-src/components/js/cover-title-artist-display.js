// Cover, Title, Artist Display
function updateDisplay(metadata) {
    const coverImg = document.getElementById('cover-image');

    if (metadata.title) {
        coverImg.src = 'data:image/png;base64,' + metadata.coverimagebase64;
        coverImg.style.display = 'block';
        $("#title").text('"' + metadata.title + '"');
        $("#artist").text(metadata.artist || '');
    } else {
        coverImg.removeAttribute('src');
        coverImg.style.display = 'none';
        $("#title").text('');
        $("#artist").text('');
    }
}