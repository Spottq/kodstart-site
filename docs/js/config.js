window.KMPO_API_BASE = (
    new URLSearchParams(window.location.search).get('api') ||
    'https://82-38-96-93.sslip.io'
).replace(/\/+$/, '');
