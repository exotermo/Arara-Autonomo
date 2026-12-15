import {mkdirSync, readFileSync, writeFileSync, existsSync, copyFileSync} from 'node:fs'
import {stripTypeScriptTypes} from 'node:module'
import {config as c} from './src/config.ts'
import {page} from './src/page.mjs'

mkdirSync('dist',{recursive:true})
const write = (file, content) => writeFileSync('dist/'+file,content)
const assets = ['/icon.svg','/claquete.svg','/jakarta.woff2','/jakarta-LICENSE.txt']
const demo = existsSync('public'+c.demo)
const captions = existsSync('public'+c.captions)
if (demo) assets.push(c.demo)
if (demo && captions) assets.push(c.captions)
for (const path of assets) copyFileSync('public'+path,'dist'+path)
for (const file of ['config','waitlist','form']) {
  const source = readFileSync('src/'+file+'.ts','utf8')
  write(file+'.js',stripTypeScriptTypes(source).replaceAll(".ts'",".js'"))
}
copyFileSync('src/style.css','dist/style.css')
write('index.html',page(demo,captions))
write('robots.txt',`User-agent: *
Allow: /
Sitemap: ${c.origin}/sitemap.xml
`)
write('sitemap.xml',`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>${c.origin}/</loc></url></urlset>`)
