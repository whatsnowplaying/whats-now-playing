// Anime.js Explode Effects for Templates
// This modifies the updateDisplay function to add anime.js explode animations

// Destructure functions from the global anime object
const { animate, utils } = anime;

// Store the original updateDisplay function
const originalUpdateDisplay = updateDisplay;

let explodeTimer = null;

// Override updateDisplay with anime.js explode effects
updateDisplay = function(metadata) {
    // Call the original display function first
    originalUpdateDisplay(metadata);

    // Add explode animation if there's content
    if (metadata.title) {
        clearTimeout(explodeTimer);
        // the previous track's explosion leaves title and artist hidden
        utils.set('#titlecard .title, #titlecard .artist', {
            translateX: 0, translateY: 0, rotate: 0, scale: 1, opacity: 1, composition: 'replace'
        });
        // Show content normally for 8 seconds, then explode
        explodeTimer = setTimeout(function() {
            // Animate title and artist flying in different directions
            animate('#titlecard .title', {
                translateX: [-200, -400],
                translateY: [0, -200],
                rotate: [0, -180],
                scale: [1, 0.3],
                opacity: [1, 0],
                duration: 2000,
                ease: 'outQuart'
            });

            animate('#titlecard .artist', {
                translateX: [200, 400],
                translateY: [0, 200],
                rotate: [0, 180],
                scale: [1, 0.3],
                opacity: [1, 0],
                duration: 2000,
                delay: 100,
                ease: 'outQuart'
            });
        }, 8000);
    }
};