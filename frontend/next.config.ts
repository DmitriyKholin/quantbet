/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    externalDir: true
  },
  headers() {
    return [
      {
        source: '/_next/webpack-hmr',
        headers: [
          {
            key: 'Access-Control-Allow-Origin',
            value: '192.168.0.108' // или конкретный домен, например 'http://192.168.0.108'
          },
          {
            key: 'Access-Control-Allow-Methods',
            value: 'GET, OPTIONS'
          }
        ]
      }
    ];
  }
};

module.exports =  {
   allowedDevOrigins: ['192.168.0.108'],
}

