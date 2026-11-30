// Anime.js Spin Effects for Templates
// This modifies the updateDisplay function to add anime.js spin animations

// Destructure functions from the global anime object
const { animate, utils } = anime;

// Store the original updateDisplay function
const originalUpdateDisplay = updateDisplay;

let spinTimer = null;

// Override updateDisplay with anime.js spin effects
updateDisplay = function(metadata) {
    // Call the original display function first
    originalUpdateDisplay(metadata);

    // Add spin animation if there's content
    if (metadata.title) {
        clearTimeout(spinTimer);
        // the previous track's spin-away leaves the card hidden
        utils.set('#titlecard', { scale: 1, rotate: 0, opacity: 1, composition: 'replace' });
        // Show content normally for 8 seconds, then spin away
        spinTimer = setTimeout(function() {
            animate('#titlecard', {
                scale: [1, 0.1],
                rotate: [0, 720],
                opacity: [1, 0],
                duration: 2000,
                ease: 'inQuart'
            });
        }, 8000);
    }
};