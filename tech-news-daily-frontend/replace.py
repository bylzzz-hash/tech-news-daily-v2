import re

with open('src/pages/Dashboard.tsx', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace imports
import_recharts = """
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, Legend, ResponsiveContainer } from 'recharts';
const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884d8', '#82ca9d', '#ffc658', '#f46a9b'];
"""
content = content.replace("import apiClient from '../api/client';", "import apiClient from '../api/client';\n" + import_recharts)

# Add global progress calculation
global_progress_code = """
  const globalProgress = pipelineState.isRunning 
    ? Math.min(100, Math.round(((Math.max(0, pipelineState.currentStep - 1)) * 100 + pipelineState.progress) / 6)) 
    : (pipelineState.status === 'completed' ? 100 : 0);
"""
content = content.replace("if (loading && !stats) return", global_progress_code + "\n  if (loading && !stats) return")

# Add global progress UI
global_progress_ui = """
        <div className="mb-6 px-4">
          <div className="flex justify-between text-sm mb-1">
            <span className="text-gray-600 font-medium">全局处理进度</span>
            <span className="font-bold text-blue-600">{globalProgress}%</span>
          </div>
          <Progress 
            percent={globalProgress} 
            showInfo={false} 
            strokeColor={{
              '0%': '#3b82f6',
              '100%': '#8b5cf6',
            }}
            strokeWidth={14}
            className="shadow-sm"
          />
        </div>
"""
content = content.replace("<Steps", global_progress_ui + "\n        <Steps")

# Replace w-24 with w-full and add AI tags
content = content.replace('className="mt-2 w-24"', 'className="mt-2 w-full pr-4"')
content = content.replace('className="text-blue-500 mt-1"', 'className="text-blue-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">✨</span> ')
content = content.replace('className="text-cyan-500 mt-1"', 'className="text-cyan-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">✨</span> ')
content = content.replace('className="text-indigo-500 mt-1"', 'className="text-indigo-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">🧠</span> ')
content = content.replace('className="text-purple-500 mt-1"', 'className="text-purple-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">📝</span> ')
content = content.replace('className="text-pink-500 mt-1"', 'className="text-pink-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">🎨</span> ')
content = content.replace('className="text-amber-500 mt-1"', 'className="text-amber-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">🛡️</span> ')

# Add Charts at the bottom
charts_ui = """
      {/* 新增底部数据图表区 */}
      <Row gutter={16} className="mt-6">
        <Col span={8}>
          <Card title="分类与标签分布" bordered={false} className="shadow-sm h-full">
            <div style={{ width: '100%', height: 250 }}>
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={stats?.category_stats || []}
                    cx="50%"
                    cy="50%"
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                    nameKey="name"
                    label={({name, percent}) => `${name} ${(percent * 100).toFixed(0)}%`}
                  >
                    {(stats?.category_stats || []).map((entry: any, index: number) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <RechartsTooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </Col>
        <Col span={8}>
          <Card title="报告来源分布" bordered={false} className="shadow-sm h-full">
            <div style={{ width: '100%', height: 250 }}>
              <ResponsiveContainer>
                <BarChart
                  data={stats?.source_stats || []}
                  layout="vertical"
                  margin={{ top: 5, right: 30, left: 20, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" />
                  <YAxis dataKey="name" type="category" width={80} tick={{fontSize: 12}} />
                  <RechartsTooltip />
                  <Bar dataKey="value" fill="#82ca9d" barSize={20} radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </Col>
        <Col span={8}>
          <Card title="高频二级标签" bordered={false} className="shadow-sm h-full">
            <div style={{ width: '100%', height: 250 }}>
              <ResponsiveContainer>
                <BarChart
                  data={stats?.tag_stats || []}
                  margin={{ top: 5, right: 30, left: 20, bottom: 25 }}
                >
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" angle={-45} textAnchor="end" height={60} tick={{fontSize: 12}} />
                  <YAxis />
                  <RechartsTooltip />
                  <Bar dataKey="value" fill="#8884d8" barSize={30} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </Col>
      </Row>
"""
content = content.replace("    </div>\n  );\n}", charts_ui + "    </div>\n  );\n}")

with open('src/pages/Dashboard.tsx', 'w', encoding='utf-8') as f:
    f.write(content)
