// Advanced Anime.js v4 Effects
// Destructure functions from the global anime object
const { animate, stagger, utils } = anime;

// Store the original updateDisplay function
const originalUpdateDisplay = updateDisplay;

// The previous track's pulse and fade-out, cancelled on each new one
let pulseAnimation = null;
let fadeOutTimer = null;
let fadeOutAnimation = null;
// the out-animation callback that runs may belong to an older update
let latestMetadata = null;

// Override updateDisplay with advanced anime.js v4 effects
updateDisplay = function(metadata) {
    latestMetadata = metadata;
    // Stagger out animation for existing content
    animate('#titlecard .title, #titlecard .artist', {
        translateX: -100,
        opacity: 0,
        duration: 400,
        delay: stagger(100),
        ease: 'inBack',
        onComplete: function() {
            // Call the original display function
            originalUpdateDisplay(latestMetadata);

            // Animate in new content if present
            if (latestMetadata.title) {
                clearTimeout(fadeOutTimer);
                if (pulseAnimation) {
                    pulseAnimation.cancel();
                }
                if (fadeOutAnimation) {
                    fadeOutAnimation.cancel();
                }
                // the previous track's fade-out leaves the card hidden
                utils.set('#titlecard', { scale: 1, opacity: 1 });

                // Reset positions
                utils.set('#titlecard .title, #titlecard .artist', {
                    translateX: 100,
                    opacity: 0
                });

                // Stagger in animation
                animate('#titlecard .title, #titlecard .artist', {
                    translateX: 0,
                    opacity: 1,
                    duration: 600,
                    delay: stagger(150, { start: 300 }),
                    ease: 'outBack(1.7)'
                });

                // Pulse animation every 3 seconds
                pulseAnimation = animate('#titlecard', {
                    scale: [1, 1.05, 1],
                    duration: 1000,
                    ease: 'inOutSine',
                    loop: true,
                    delay: 2000
                });

                // Stop pulse and fade out after 10 seconds
                fadeOutTimer = setTimeout(function() {
                    pulseAnimation.pause();
                    fadeOutAnimation = animate('#titlecard', {
                        scale: 1,
                        opacity: 0,
                        duration: 800,
                        ease: 'inOutQuart'
                    });
                }, 10000);
            }
        }
    });
};