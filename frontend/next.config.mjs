/** @type {import('next').NextConfig} */
const nextConfig = {
  typescript: {
    ignoreBuildErrors: true,
  },
  images: {
    unoptimized: true,
  },
  // Disable Turbopack — it hangs on Windows with large dep trees (framer-motion, radix-ui, recharts)
  // Use stable webpack bundler instead
  experimental: {
    // Tree-shake large icon/component libraries so only imported members are compiled
    optimizePackageImports: [
      "lucide-react",
      "framer-motion",
      "@radix-ui/react-dialog",
      "@radix-ui/react-dropdown-menu",
      "@radix-ui/react-tabs",
      "@radix-ui/react-tooltip",
      "@radix-ui/react-scroll-area",
      "recharts",
    ],
  },
}

export default nextConfig
