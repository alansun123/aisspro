#!/usr/bin/env python3
"""生成AI智能选址系统-交互原型设计文档"""
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

# 设置全局字体
style = doc.styles['Normal']
style.font.name = 'Microsoft YaHei'
style.font.size = Pt(10.5)

def add_table(doc, headers, rows, col_count=None):
    if col_count is None:
        col_count = len(headers)
    table = doc.add_table(rows=len(rows)+1, cols=col_count, style='Table Grid')
    table.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for i, header in enumerate(headers):
        table.rows[0].cells[i].text = str(header)
        for p in table.rows[0].cells[i].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(10)
    for r_idx, row_data in enumerate(rows):
        for c_idx, val in enumerate(row_data):
            table.rows[r_idx+1].cells[c_idx].text = str(val)
            for p in table.rows[r_idx+1].cells[c_idx].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)
    return table

# 标题
title = doc.add_heading('AI智能选址系统 - 交互原型设计', level=1)
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_paragraph('')

# 基本信息
info = [('版本号','V1.0'),('创建日期','2026年11月24日'),('工具','Axure RP 10 / Figma'),
        ('设计者','黄十四 (UI/UX设计师)'),('参考文档','合同附件二_业务需求规格说明书.docx')]
table = doc.add_table(rows=len(info), cols=2, style='Table Grid')
for i,(label,value) in enumerate(info):
    table.rows[i].cells[0].text = str(label)
    table.rows[i].cells[1].text = str(value)
doc.add_paragraph('')

# 一、设计规范
doc.add_heading('一、设计规范', level=2)
doc.add_paragraph('1. 设计风格：简洁、专业、数据驱动', level=3)
doc.add_paragraph('2. 主色调：#1890FF（科技蓝）/ #00B42A（成功绿）/ #FFA500（警告橙）/ #FF4D4F（危险红）', level=3)
doc.add_paragraph('3. 字体：PingFang SC / Microsoft YaHei', level=3)
doc.add_paragraph('4. 栅格：24列栅格系统，间距8px基准', level=3)

add_table(doc, ['元素','规范'], [
    ['标题字号','24px / 18px / 16px'],
    ['正文字号','14px'],
    ['辅助文字','12px'],
    ['行高','1.5倍'],
    ['圆角','4px / 8px'],
    ['阴影','box-shadow: 0 2px 8px rgba(0,0,0,0.08)'],
])

# 二、页面原型设计
doc.add_heading('二、页面原型设计', level=2)

pages = [
    {
        'name': '1. 首页（Dashboard）',
        'desc': '数据总览与快捷操作入口',
        'sections': [
            ('顶部导航栏', 'Logo + 系统名称 | 搜索框 | 通知图标 | 用户头像下拉菜单'),
            ('快捷入口区', '选址评估 | 数据看板 | 竞品分析 | 报告中心 | 系统管理'),
            ('数据总览卡片', '今日评估数 | 收藏方案数 | 预警数量 | 数据更新时间'),
            ('最近操作记录', '最近评估方案列表 | 最近下载报告列表'),
            ('系统公告栏', '最新版本通知 | 功能更新说明 | 维护公告'),
        ]
    },
    {
        'name': '2. 选址评估页',
        'desc': '核心功能页面：地图标注、评分展示、对比分析',
        'sections': [
            ('地图区域（左侧70%）', 'Mapbox地图 | 搜索框 | 缩放控制 | 图层开关 | 测距工具'),
            ('侧边面板（右侧30%）', '品牌类型选择 | 预算范围输入 | 目标城市 | 开始选址按钮'),
            ('评分结果卡片', '综合评分（环形图）| 评分等级（优/良/中/差）| 维度分解（雷达图）'),
            ('方案对比区', '多方案并列对比表 | 评分差异高亮 | 导出对比报告按钮'),
            ('收藏操作', '收藏按钮 | 分享按钮 | 生成报告按钮'),
        ]
    },
    {
        'name': '3. 数据看板页',
        'desc': '多维度数据图表与筛选器',
        'sections': [
            ('筛选器栏', '时间范围 | 城市选择 | 品牌类型 | 业态分类'),
            ('核心指标卡片', '总评估数 | 平均评分 | 优级占比 | 平均响应时间'),
            ('趋势图表', '评分趋势折线图 | 城市分布柱状图 | 品牌类型饼图'),
            ('数据表格', '评估方案列表 | 排序 | 筛选 | 分页'),
            ('导出按钮', '导出Excel | 导出PDF | 导出数据'),
        ]
    },
    {
        'name': '4. 竞品分析页',
        'desc': '热力图、竞争度分析',
        'sections': [
            ('地图区域（左侧70%）', '竞品分布地图 | 业态筛选下拉框 | 半径选择器'),
            ('热力图控制', '热力图开关 | 透明度滑块 | 颜色方案选择'),
            ('竞争度面板（右侧30%）', '竞争度评分 | 竞品数量 | 集中度指数 | 竞争度评级'),
            ('竞品列表', '竞品名称 | 评分 | 评论数 | 人均消费 | 营业时间'),
            ('分析图表', '竞品分布饼图 | 业态占比柱状图 | 趋势折线图'),
        ]
    },
    {
        'name': '5. 报告中心页',
        'desc': '报告列表、报告生成、报告导出',
        'sections': [
            ('报告列表', '报告缩略图 | 报告名称 | 生成时间 | 状态 | 操作按钮'),
            ('报告详情', '选址概况 | 综合评分 | 维度分解 | 竞品分析 | 风险评估'),
            ('操作按钮', '下载报告 | 分享报告 | 删除报告 | 预览报告'),
            ('生成报告面板', '选择方案 | 选择模板 | 自定义标题/Logo | 生成按钮'),
            ('模板管理', '模板列表 | 创建模板 | 编辑模板 | 删除模板'),
        ]
    },
    {
        'name': '6. 管理后台页',
        'desc': '用户管理、系统配置、日志审计',
        'sections': [
            ('左侧菜单', '用户管理 | 角色管理 | 系统配置 | 数据管理 | 日志审计 | 系统监控'),
            ('用户管理区', '用户列表 | 新增用户 | 编辑用户 | 删除用户 | 角色分配'),
            ('角色管理区', '角色列表 | 权限配置（RBAC）| 角色分配'),
            ('系统配置区', '评分权重配置 | 数据源配置 | 通知规则配置 | 参数配置'),
            ('日志审计区', '操作日志列表 | 筛选条件 | 导出日志 | 日志统计图表'),
            ('系统监控区', 'CPU/内存图表 | API调用统计 | 错误日志 | 告警通知'),
        ]
    },
]

for page in pages:
    doc.add_heading(page['name'], level=3)
    doc.add_paragraph(page['desc'])
    doc.add_paragraph('')
    
    sections_data = []
    for section_name, section_desc in page['sections']:
        sections_data.append([section_name, section_desc])
    
    add_table(doc, ['区域', '组件与功能'], sections_data)
    doc.add_paragraph('')

# 三、交互规范
doc.add_heading('三、交互规范', level=2)

add_table(doc, ['交互类型', '规范说明'], [
    ['页面跳转', '点击菜单项跳转页面，面包屑导航显示当前位置'],
    ['弹窗', '确认操作使用Modal弹窗，提示信息使用Toast通知'],
    ['表单验证', '实时验证，错误提示显示在输入框下方'],
    ['加载状态', '数据加载时显示Loading骨架屏，超时显示重试按钮'],
    ['空状态', '无数据时显示空状态插画 + 操作引导'],
    ['分页', '默认每页20条，支持切换10/20/50/100条'],
    ['排序', '支持按时间/评分/名称等字段排序'],
    ['筛选', '支持多维度组合筛选，筛选条件可保存为方案'],
])

# 四、原型文件清单
doc.add_heading('四、原型文件清单', level=2)
add_table(doc, ['序号', '文件名称', '页面', '页数量'], [
    ['1', '01_首页原型.fig', '首页（Dashboard）', '1'],
    ['2', '02_选址评估原型.fig', '选址评估页', '1'],
    ['3', '03_数据看板原型.fig', '数据看板页', '1'],
    ['4', '04_竞品分析原型.fig', '竞品分析页', '1'],
    ['5', '05_报告中心原型.fig', '报告中心页', '1'],
    ['6', '06_管理后台原型.fig', '管理后台页', '1'],
    ['7', '07_用户登录原型.fig', '登录/注册页', '1'],
    ['8', '08_移动端原型.fig', '移动端适配页面', '1'],
    ['合计', '', '8个页面', '8'],
])

# 签署信息
doc.add_paragraph('')
para = doc.add_paragraph()
run = para.add_run('文档签署：')
run.bold = True
doc.add_paragraph('UI/UX设计师：黄十四')
doc.add_paragraph('Product Owner：甲方项目对接人')
doc.add_paragraph('生效日期：2026年11月24日')

doc.save('AI智能选址系统/03_交互原型设计.docx')
print('03_交互原型设计.docx 创建成功')
