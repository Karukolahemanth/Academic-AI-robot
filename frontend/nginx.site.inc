root /usr/share/nginx/html;
index index.html;
server_tokens off;
# The default combined access log and ordinary upstream error lines include URLs.
access_log /dev/stdout status_only if=$gateway_error;
error_log /dev/stderr crit;
add_header X-Content-Type-Options nosniff always;
add_header X-Frame-Options DENY always;
add_header Referrer-Policy no-referrer always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'self'" always;
gzip off;

location ~ ^/(api/|health/(live|ready)$) {
    resolver 127.0.0.11 valid=10s ipv6=off;
    set $api_host backend:5000;
    proxy_pass http://$api_host;
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 5s;
    proxy_read_timeout 30s;
}

location /assets/ {
    try_files $uri =404;
    expires 365d;
    gzip on;
    gzip_vary on;
    gzip_min_length 512;
    gzip_types application/javascript text/javascript text/css image/svg+xml;
}

location / {
    expires -1;
    try_files $uri $uri/ /index.html;
}
