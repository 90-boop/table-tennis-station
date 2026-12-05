import type { NextConfig } from 'next';

const apiProxyTarget = process.env.DEV_API_PROXY_TARGET?.replace(/\/+$/, '');

const nextConfig: NextConfig = {
  async rewrites() {
    if (process.env.NODE_ENV !== 'development' || !apiProxyTarget) return [];
    return [{ source: '/api/:path*', destination: `${apiProxyTarget}/api/:path*` }];
  },
};

export default nextConfig;
