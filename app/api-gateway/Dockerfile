FROM nginx:1.25-alpine

# Remove default config
RUN rm /etc/nginx/conf.d/default.conf

# Copy our config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Security — nginx runs as nginx user by default (not root)
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
