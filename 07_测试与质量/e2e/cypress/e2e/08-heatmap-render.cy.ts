/**
 * E2E · F-001 竞品热力图渲染耗时（NF-001 第二条验收：热力图渲染 < 3s）
 *
 * 背景：
 * - F-001 竞品热力图已交付（前端提交 ec18c25）：组件 `CompetitorHeatmap.vue`，
 *   纯函数计算在 `src/utils/heatmap.ts`，数据为构建期复制的合成竞品 fixture
 *   （`public/data/competitors.csv`，产物不入库，缺失时组件降级提示、不伪造数据）。
 * - 热力图在评估页**无条件渲染**（不依赖评估结果），登录后进入评估页即可见。
 *
 * 测量口径（双指标，**验收以 A 为准**）：
 * - **A「端到端首屏可见」**：从页面导航开始 → canvas 完成首次绘制**且热力格已可见**。
 *   页面内用 `performance.now()` 打点（其原点即本次导航起点）；
 *   绘制完成用 **requestAnimationFrame 双帧确认**，避免在 canvas 尚未落帧时取数。
 * - **B「组件内部渲染」**：竞品 CSV 加载完成 → 热力计算 → draw() 结束，
 *   由 Resource Timing（`competitors.csv` 的 `responseEnd`）与 A 的落帧时刻相减得到。
 *
 * 「热力格已可见」的判定（两者同时满足，避免把「只有底色/半径圈」误判成已渲染）：
 * 1. DOM 摘要「命中网格 N 个」中 N ≥ 1 —— 说明热力格已算出并触发 draw()；
 * 2. canvas 像素扫描存在**整块纯色区域**（≥100 px 的同色块，热力格是实心矩形；
 *    底色 #f5f7fa 与半径圈描边都是大面积/细线，不满足该判据）。
 *
 * 判据：A 的 max_ms < 3000ms 即「热力图渲染 < 3s」达标。
 * 口径声明：本地单机开发栈 + SYNTHETIC DATA，非生产拓扑，
 * 合同性能验收须在交付环境复跑 —— 本地产物不作验收结论。
 */
import path from 'path'

/** 采样次数（NF-001 要求 ≥ 5） */
const SAMPLE_COUNT = 5

/** SLA：热力图渲染 < 3s（毫秒） */
const SLA_MS = 3000

/**
 * 产物路径（`07_测试与质量/reports/performance/s3_heatmap_render.json`）。
 *
 * 用 `Cypress.config('projectRoot')`（= `07_测试与质量/e2e`）而不是 `__dirname` ——
 * spec 会被 webpack 打包，`__dirname` 在浏览器上下文中为空，会把路径解析到文件系统根目录。
 */
const ARTIFACT_PATH = path.resolve(
  Cypress.config('projectRoot'),
  '../reports/performance/s3_heatmap_render.json',
)

/** 画布底色（组件 `draw()` 先铺 #f5f7fa） */
const BACKGROUND_RGB = { r: 245, g: 247, b: 250 }

/** 视为「整块纯色」的最小像素数（热力格为实心矩形，描边/抗锯齿色达不到该量级） */
const SOLID_BLOCK_MIN_PIXELS = 100

/** 单次采样的原始数据 */
interface IHeatmapSample {
  /** 采样序号（1 起） */
  sample_index: number
  /** 画布首次出现不透明像素的时刻（相对导航起点） */
  first_paint_ms: number
  /** 首次检测到热力格可见的时刻 */
  heatmap_visible_ms: number
  /** 双帧确认后的时刻（**判据 A 取此值**，偏保守） */
  confirmed_ms: number
  /** 竞品 CSV 响应完成时刻（Resource Timing，null 表示未取到） */
  csv_response_end_ms: number | null
  /** 判据 B：CSV 加载完成 → 热力计算 → draw() 结束 */
  internal_render_ms: number | null
  /** 命中网格数（DOM 摘要） */
  hit_grid_cells: number
  /** 半径内竞品数（DOM 摘要） */
  covered_stores: number
  /** 最高强度（DOM 摘要） */
  max_intensity: number
  /** 实际生效的分析半径（米，DOM 控件读数） */
  radius_m: number
  /** canvas 中的整块纯色数量 */
  solid_color_blocks: number
  /** canvas 像素总数 */
  canvas_pixels: number
}

/**
 * 在浏览器上下文中测量一次热力图渲染耗时。
 *
 * 该函数由 `cy.window().then(...)` 驱动，在 AUT 窗口内取 `performance.now()`，
 * 起点即本次文档导航起点（`performance.timeOrigin`）。
 *
 * @param win AUT 窗口。
 * @returns 一次采样的原始数据。
 */
function measureHeatmapRender(win: Window): Promise<IHeatmapSample> {
  return new Promise((resolve, reject) => {
    const deadline = win.performance.now() + 20000
    let firstPaintMs: number | null = null

    /** 读取 DOM 摘要（命中网格 / 半径内竞品 / 最高强度） */
    const readSummary = (): { cells: number; stores: number; intensity: number; radius: number } => {
      const text = win.document.querySelector('.competitor-heatmap__summary')?.textContent ?? ''
      const cells = /命中网格\s*(\d+)/.exec(text)
      const stores = /半径内竞品\s*(\d+)/.exec(text)
      const intensity = /最高强度\s*([\d.]+)/.exec(text)
      const radiusText = win.document.querySelector('.competitor-heatmap__radius')?.textContent ?? ''
      const radius = /(\d+)\s*m/.exec(radiusText)
      return {
        cells: cells ? Number(cells[1]) : 0,
        stores: stores ? Number(stores[1]) : 0,
        intensity: intensity ? Number(intensity[1]) : 0,
        radius: radius ? Number(radius[1]) : 0,
      }
    }

    /** 扫描 canvas：统计不透明像素与整块纯色数量 */
    const scanCanvas = (
      canvas: HTMLCanvasElement,
    ): { opaque: number; solidBlocks: number; pixels: number } => {
      const context = canvas.getContext('2d')
      if (!context) return { opaque: 0, solidBlocks: 0, pixels: 0 }
      const { data } = context.getImageData(0, 0, canvas.width, canvas.height)
      const counter = new Map<number, number>()
      let opaque = 0
      for (let i = 0; i < data.length; i += 4) {
        if (data[i + 3] === 0) continue
        opaque += 1
        const key = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2]
        counter.set(key, (counter.get(key) ?? 0) + 1)
      }
      const backgroundKey = (BACKGROUND_RGB.r << 16) | (BACKGROUND_RGB.g << 8) | BACKGROUND_RGB.b
      let solidBlocks = 0
      counter.forEach((count, key) => {
        if (key === backgroundKey) return
        if (count >= SOLID_BLOCK_MIN_PIXELS) solidBlocks += 1
      })
      return { opaque, solidBlocks, pixels: canvas.width * canvas.height }
    }

    const retry = (): void => {
      if (win.performance.now() > deadline) {
        reject(new Error('热力图在 20s 内未渲染出可见热力格（命中网格 ≥ 1 且 canvas 存在整块纯色）'))
        return
      }
      win.requestAnimationFrame(step)
    }

    const step = (): void => {
      const canvas = win.document.querySelector(
        'canvas.competitor-heatmap__canvas',
      ) as HTMLCanvasElement | null
      if (!canvas || !canvas.width || !canvas.height) {
        retry()
        return
      }
      const scan = scanCanvas(canvas)
      if (firstPaintMs === null && scan.opaque > 0) {
        firstPaintMs = win.performance.now()
      }
      const summary = readSummary()
      if (summary.cells < 1 || scan.solidBlocks < 1) {
        retry()
        return
      }

      const detectedMs = win.performance.now()
      // 双帧确认：像素已真正落帧、不是瞬时态
      win.requestAnimationFrame(() => {
        win.requestAnimationFrame(() => {
          const confirmed = scanCanvas(canvas)
          if (confirmed.solidBlocks < 1) {
            retry()
            return
          }
          const confirmedMs = win.performance.now()
          const entries = win.performance.getEntriesByType('resource') as PerformanceResourceTiming[]
          const csvEntry = entries.find((entry) => entry.name.includes('competitors.csv'))
          const csvResponseEnd = csvEntry ? csvEntry.responseEnd : null
          resolve({
            sample_index: 0,
            first_paint_ms: Number((firstPaintMs ?? detectedMs).toFixed(1)),
            heatmap_visible_ms: Number(detectedMs.toFixed(1)),
            confirmed_ms: Number(confirmedMs.toFixed(1)),
            csv_response_end_ms:
              csvResponseEnd === null ? null : Number(csvResponseEnd.toFixed(1)),
            internal_render_ms:
              csvResponseEnd === null ? null : Number((confirmedMs - csvResponseEnd).toFixed(1)),
            hit_grid_cells: summary.cells,
            covered_stores: summary.stores,
            max_intensity: summary.intensity,
            radius_m: summary.radius,
            solid_color_blocks: confirmed.solidBlocks,
            canvas_pixels: confirmed.pixels,
          })
        })
      })
    }

    win.requestAnimationFrame(step)
  })
}

/**
 * 计算百分位（与 `performance/test_performance_sla.py` 的口径一致）。
 *
 * @param values 样本集合。
 * @param percentile 百分位（如 95）。
 * @returns 百分位数值。
 */
function percentile(values: number[], p: number): number {
  if (!values.length) return Number.NaN
  const ordered = [...values].sort((a, b) => a - b)
  const index = Math.min(ordered.length - 1, Math.max(0, Math.round((p / 100) * ordered.length) - 1))
  return ordered[index]
}

describe('E2E F-001 竞品热力图渲染耗时（NF-001 ② 热力图渲染 < 3s）', () => {
  beforeEach(() => {
    // 走既有鉴权守卫与登录命令（口令只从环境变量读）
    cy.login('/location/evaluate')
  })

  it('test_heatmap_render_time_is_within_3s_sla', () => {
    const samples: IHeatmapSample[] = []

    for (let index = 0; index < SAMPLE_COUNT; index += 1) {
      // 每次采样都是一次**全新导航**（timeOrigin 随文档重置）
      cy.visit('/location/evaluate')
      cy.window()
        .then((win) => measureHeatmapRender(win))
        .then((sample) => {
          samples.push({ ...sample, sample_index: index + 1 })
          cy.log(
            `采样 ${index + 1}/${SAMPLE_COUNT}：A(双帧确认)=${sample.confirmed_ms}ms，` +
              `B(内部渲染)=${sample.internal_render_ms ?? 'n/a'}ms，` +
              `命中网格=${sample.hit_grid_cells}`,
          )
        })
    }

    cy.then(() => {
      expect(samples.length, '采样次数不足').to.equal(SAMPLE_COUNT)

      const criterionA = samples.map((sample) => sample.confirmed_ms)
      const criterionB = samples
        .map((sample) => sample.internal_render_ms)
        .filter((value): value is number => value !== null)

      const errors = samples.filter((sample) => sample.hit_grid_cells < 1).length
      const min = Math.min(...criterionA)
      const max = Math.max(...criterionA)
      const mean = criterionA.reduce((sum, value) => sum + value, 0) / criterionA.length

      const report = {
        scenario: 'NF-001 ② 竞品热力图渲染耗时（F-001 竞品热力图）',
        sla_seconds: SLA_MS / 1000,
        criterion: 'NF-001 ② 热力图渲染 < 3s（判据 A：端到端首屏可见，max_ms < 3000）',
        requests: samples.length,
        errors,
        error_rate: Number((errors / samples.length).toFixed(4)),
        min_ms: Number(min.toFixed(1)),
        mean_ms: Number(mean.toFixed(1)),
        p50_ms: Number(percentile(criterionA, 50).toFixed(1)),
        p95_ms: Number(percentile(criterionA, 95).toFixed(1)),
        max_ms: Number(max.toFixed(1)),
        analysis_radius_m: samples[0]?.radius_m ?? null,
        hit_grid_cells: samples[0]?.hit_grid_cells ?? null,
        covered_stores: samples[0]?.covered_stores ?? null,
        measured_at: new Date().toISOString(),
        data_source: 'FIXTURE',
        synthetic_notice:
          'SYNTHETIC DATA —— 竞品点集来自 06_数据工程/data/fixtures/competitors.csv（固定种子合成，' +
          'data_source=FIXTURE），强度数值不代表真实客流竞争强度，不可作为真实经营结论',
        environment: '本地单机开发栈（前端 Vite dev server + 后端 QA 专用实例，本机 127.0.0.1 直连）',
        topology_note: '本地开发栈 · 非生产拓扑 · 仅作 Sprint 2 收口基线',
        acceptance_note: '合同性能验收（≤3s）须在交付环境复跑；本地数字不作验收结论',
        backend_url: String(Cypress.env('apiBaseUrl')),
        frontend_url: String(Cypress.config('baseUrl')),
        criterion_a_first_screen_visible: {
          definition:
            '页面导航开始 → canvas 完成首次绘制且热力格可见（DOM「命中网格 ≥ 1」+ canvas 存在整块纯色 ≥100px）；' +
            '双帧 requestAnimationFrame 确认后取数',
          samples: criterionA,
        },
        criterion_b_internal_render: {
          definition:
            '竞品 CSV 响应完成（Resource Timing responseEnd）→ 热力计算 → draw() 结束（双帧确认时刻）',
          samples: criterionB,
          min_ms: criterionB.length ? Number(Math.min(...criterionB).toFixed(1)) : null,
          mean_ms: criterionB.length
            ? Number(
                (criterionB.reduce((sum, value) => sum + value, 0) / criterionB.length).toFixed(1),
              )
            : null,
          p50_ms: criterionB.length ? Number(percentile(criterionB, 50).toFixed(1)) : null,
          p95_ms: criterionB.length ? Number(percentile(criterionB, 95).toFixed(1)) : null,
          max_ms: criterionB.length ? Number(Math.max(...criterionB).toFixed(1)) : null,
        },
        percentile_method:
          'index = min(n-1, max(0, round(p/100*n)-1))（与 performance/test_performance_sla.py 同口径）；n=5 时 p95 = max',
        samples_detail: samples,
        notes: [
          '每次采样均为一次全新页面导航，performance.now() 原点即该次导航起点',
          '第 2~5 次采样的静态资源（JS/CSS）走浏览器 HTTP 缓存，首屏加载因此更快；热力图本身的 CSV 取数由组件以 cache:no-cache 发起，每次都重新拉取',
          '热力图在评估页无条件渲染，不依赖评估结果；本测量不触发评估接口',
        ],
      }

      cy.writeFile(ARTIFACT_PATH, report, { encoding: 'utf8' })
      cy.log(`产物已写入：${ARTIFACT_PATH}`)

      expect(errors, '存在未渲染出热力格的采样').to.equal(0)
      expect(samples.length, '采样次数不足 5').to.be.at.least(5)
      expect(max, `热力图渲染 max ${max}ms 超出 SLA ${SLA_MS}ms`).to.be.lessThan(SLA_MS)
    })
  })
})
