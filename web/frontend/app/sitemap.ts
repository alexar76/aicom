import type { MetadataRoute } from 'next';
import { isFactoryLanding } from '@/lib/siteRole';
import { BLOG_POSTS } from '@/content/blogPosts';
import { listBuilds } from '@/lib/server-api';

const site = (process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000').replace(/\/$/, '');

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  if(isFactoryLanding()) return ['', '/ru/', '/es/', '/fr/', '/zh/'].map(path=>({url:`https://modeldev.modelmarket.dev${path || '/'}`,changeFrequency:'weekly' as const,priority:path?0.8:1}));
  const core = ['', '/about', '/docs', '/benchmark', '/updates', '/blog', '/launch-kit', '/badge', '/builds'].map(
    (path) => ({
      url: `${site}${path}`,
      lastModified: new Date(),
      changeFrequency: 'daily' as const,
      priority: path === '' ? 1 : 0.7,
    }),
  );
  const blog = BLOG_POSTS.map((post) => ({
    url: `${site}/blog/${post.slug}`,
    lastModified: new Date(post.publishedAt),
    changeFrequency: 'weekly' as const,
    priority: 0.6,
  }));
  // `/build/prod-…` previews are replays, not articles. Other build ids, if any, stay listed.
  let builds: MetadataRoute.Sitemap = [];
  try {
    const recent = await listBuilds(50);
    builds = recent
      .filter((b) => !b.id.startsWith('prod-'))
      .map((b) => ({
        url: `${site}/build/${b.id}`,
        lastModified: b.created_at ? new Date(b.created_at * 1000) : new Date(),
        changeFrequency: 'weekly' as const,
        priority: 0.5,
      }));
  } catch {
    builds = [];
  }
  return [...core, ...blog, ...builds];
}
