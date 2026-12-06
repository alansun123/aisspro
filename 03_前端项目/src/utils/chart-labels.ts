/**
 * 图表轴标签折行（评审 #4：窄视口）
 *
 * 窄视口下图表容器只有 280px 左右宽，5 个中文维度标签横排会互相重叠（贡献度柱图 x 轴）
 * 或被容器边缘裁掉（雷达图轴名）。折行后单行宽度可控，不必把字号压到不可读。
 *
 * 折行规则：按「行数最少、行宽尽量均衡」切分，例如
 * - `可视性与可达性` + maxChars=5 → `可视性与\n可达性`
 * - `客群匹配度` + maxChars=4 → `客群匹\n配度`
 * - `竞争环境` + maxChars=4 → 不折行
 */

/**
 * 把标签按每行最多 `maxChars` 个字符折行（以 `\n` 连接）。
 *
 * - 已含换行的标签原样返回（避免二次折行破坏既有排版）；
 * - `maxChars` 非正整数时原样返回（不猜调用方意图）；
 * - 标签长度不超过 `maxChars` 时不折行。
 */
export function wrapAxisLabel(label: string, maxChars: number): string {
  if (!Number.isInteger(maxChars) || maxChars < 1) return label
  if (label.includes('\n')) return label

  const chars = Array.from(label)
  const lineCount = Math.ceil(chars.length / maxChars)
  if (lineCount <= 1) return label

  const lineSize = Math.ceil(chars.length / lineCount)
  const lines: string[] = []
  for (let index = 0; index < chars.length; index += lineSize) {
    lines.push(chars.slice(index, index + lineSize).join(''))
  }
  return lines.join('\n')
}
