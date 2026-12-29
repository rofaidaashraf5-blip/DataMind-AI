/** @type {import('next').NextConfig} */
const staticExport = process.env.STATIC_EXPORT === "1";

const nextConfig = {
  reactStrictMode: true,
  // The single-container deploy (Render) builds a static export that FastAPI serves.
  // Local dev / docker-compose keep the normal Next server plus the /api rewrite.
  ...(staticExport
    ? { output: "export", trailingSlash: true, images: { unoptimized: true } }
    : {
        async rewrites() {
          const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
          return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
        },
      }),
};
export default nextConfig;
