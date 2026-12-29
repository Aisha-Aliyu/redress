// Vercel's script counts page views without cookies. Until it has loaded, events wait here.
window.vaq ??= [];
window.va ??= (...event) => window.vaq.push(event);
