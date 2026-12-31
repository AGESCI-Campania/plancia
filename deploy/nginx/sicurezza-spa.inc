# Intestazioni di sicurezza della SPA (incluse da default.conf.template). Le risposte di Django
# hanno già le proprie (SECURE_CSP e SECURE_* in config/settings): qui solo file statici.
# nginx non eredita add_header nelle location che ne hanno di propri: l'include va ripetuto.
#
# - blob: anteprime delle foto (img-src) e del PDF del diario (frame-src), mai script
#   (deroga al § 6.1 delle linee guida, in CLAUDE.md)
# - img-src https: immagini esterne nei template email e nel footer
# - connect-src: elenco dei comuni (EdizioniComune.vue)
# - form-action: login SSO e social sono POST a Django che rimanda al provider; i browser
#   applicano la regola a tutta la catena di redirect: attivando un provider, riprovare il login
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob: https:; connect-src 'self' https://comuni-ita.nicolorebaioli.dev; frame-src 'self' blob:; worker-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self' https://auth.agescicampania.net https://accounts.google.com https://login.microsoftonline.com https://appleid.apple.com; frame-ancestors 'none'" always;
add_header X-Frame-Options "DENY" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "same-origin" always;
