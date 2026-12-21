/**
 * 构建期复制竞品 fixture 到前端静态目录（**产物不入库**）
 *
 * - 源：`06_数据工程/data/fixtures/competitors.csv`（**SYNTHETIC DATA 合成数据**，只读引用，不修改）
 * - 目标：`03_前端项目/public/data/competitors.csv`（已被 `.gitignore` 忽略）
 *
 * 说明：竞品 CSV **不进仓库**，只在本地构建/开发时复制一份供前端 fetch。
 * 源文件缺失时不阻塞构建，只打印告警（前端会显示「数据未就绪」提示）。
 */
import { copyFile, mkdir, stat } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const sourceFile = resolve(scriptDir, '../../06_数据工程/data/fixtures/competitors.csv')
const targetFile = resolve(scriptDir, '../public/data/competitors.csv')

async function main() {
  try {
    await stat(sourceFile)
  } catch {
    console.warn(`[copy:competitors] 未找到源文件 ${sourceFile}，跳过复制（竞品热力图将提示「数据未就绪」）`)
    return
  }
  await mkdir(dirname(targetFile), { recursive: true })
  await copyFile(sourceFile, targetFile)
  console.log(`[copy:competitors] 已复制到 ${targetFile}`)
}

main().catch((error) => {
  const message = error instanceof Error ? error.message : String(error)
  console.warn(`[copy:competitors] 复制失败：${message}（不阻塞构建）`)
})
