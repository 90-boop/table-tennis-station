import type { NextConfig } from 'next';

const apiProxyTarget = (
  process.env.API_PROXY_TARGET
  || (process.env.NODE_ENV === 'development'
    ? process.env.DEV_API_PROXY_TARGET
    : 'https://table-tennis-station-api-preview.onrender.com')
)?.replace(/\/+$/, '');

const nextConfig: NextConfig = {
  async rewrites() {
    if (!apiProxyTarget) return [];
    return [{ source: '/api/:path*', destination: `${apiProxyTarget}/api/:path*` }];
  },
};

export default nextConfig;
