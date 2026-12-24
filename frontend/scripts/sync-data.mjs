// 将数据处理产出的 JSON 同步到前端 public/data，供浏览器静态访问。
// 源目录: ../data/output   目标目录: ./public/data
import { cp, mkdir, readdir, rm, stat } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const src = resolve(here, '../../data/output')
const dest = resolve(here, '../public/data')

async function main() {
  const info = await stat(src).catch(() => null)
  if (!info || !info.isDirectory()) {
    console.error(`[sync-data] 未找到数据目录: ${src}`)
    console.error('[sync-data] 请先在 steam-data-processing 下运行 python run_pipeline.py 生成 data/output')
    process.exit(1)
  }
  // 清空目标目录后全量复制，避免上次残留的多余分页文件
  await rm(dest, { recursive: true, force: true })
  await mkdir(dest, { recursive: true })
  await cp(src, dest, { recursive: true })
  const files = await readdir(dest)
  console.log(`[sync-data] 已同步 ${files.length} 个顶层条目: ${src} -> ${dest}`)
}

main().catch((err) => {
  console.error('[sync-data] 同步失败:', err)
  process.exit(1)
})
