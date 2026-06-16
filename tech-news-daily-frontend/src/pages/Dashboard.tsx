import { useEffect, useState, useRef } from 'react';
import { Card, Row, Col, Statistic, Steps, Spin, message, Button, Progress, Tag, Space, Divider, Tooltip } from 'antd';
import {
  CloudDownloadOutlined,
  TagOutlined,
  FileSyncOutlined,
  RobotOutlined,
  ThunderboltOutlined,
  DashboardOutlined,
  SafetyCertificateOutlined,
  FireOutlined,
  ReloadOutlined,
  RiseOutlined,
  FallOutlined,
  MinusOutlined
} from '@ant-design/icons';
import apiClient from '../api/client';

import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer } from 'recharts';
const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884d8', '#82ca9d', '#ffc658', '#f46a9b'];


export default function Dashboard() {
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [hotKeywords, setHotKeywords] = useState<any[]>([]);
  const [hotKeywordsLoading, setHotKeywordsLoading] = useState(false);
  const [tagHeatData, setTagHeatData] = useState<any[]>([]);
  const [tagHeatLoading, setTagHeatLoading] = useState(false);
  
  // Pipeline state
  const [pipelineState, setPipelineState] = useState({
    isRunning: false,
    currentStep: 0,
    progress: 0,
    stepInfo: "",
    logs: [] as string[],
    status: "idle" // idle, running, completed, failed
  });
  
  const pollTimerRef = useRef<any>(null);

  const startPipeline = async () => {
    try {
      setPipelineState({
        isRunning: true,
        currentStep: 0,
        progress: 0,
        stepInfo: "正在初始化任务...",
        logs: [],
        status: "running"
      });
      
      // 同样使用 Nginx 代理，而不是写死 localhost
      const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';
      const res = await fetch(`${API_BASE_URL}/trigger-pipeline-stream`, { method: 'POST' });
      if (!res.ok) throw new Error('Failed to start pipeline');
      const data = await res.json();
      const taskId = data.task_id;
      
      let offset = 0;
      
      const poll = async () => {
        try {
          const statusRes = await fetch(`${API_BASE_URL}/pipeline-status/${taskId}?offset=${offset}`);
          if (statusRes.ok) {
            const statusData = await statusRes.json();
            
            setPipelineState(prev => ({
              ...prev,
              currentStep: statusData.current_step,
              progress: statusData.progress,
              stepInfo: statusData.step_info,
              status: statusData.status,
              logs: statusData.logs.length > 0 ? [...prev.logs, ...statusData.logs] : prev.logs
            }));
            
            offset = statusData.next_offset;
            
            if (statusData.status === 'completed' || statusData.status === 'failed') {
              setPipelineState(prev => ({ ...prev, isRunning: false }));
              if (statusData.status === 'completed') {
                message.success('数据采集与分析流程执行完毕！');
                fetchStats(); // 刷新数据
              } else {
                message.error('流程执行失败，请查看控制台日志');
              }
              return; // stop polling
            }
          }
        } catch (e) {
          console.error('Poll error', e);
        }
        pollTimerRef.current = setTimeout(poll, 2000);
      };
      
      poll();
    } catch (e) {
      console.error(e);
      message.error("启动任务失败，请检查后端服务");
      setPipelineState(prev => ({ ...prev, isRunning: false, status: "failed" }));
    }
  };

  useEffect(() => {
    return () => {
      if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
    };
  }, []);

  const fetchStats = async () => {
    try {
      const { data } = await apiClient.get('/stats');
      setStats(data);
    } catch (err) {
      console.error('无法获取统计数据', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
    // 定时刷新
    const interval = setInterval(fetchStats, 10000);
    return () => clearInterval(interval);
  }, []);

  const fetchHotKeywords = async () => {
    setHotKeywordsLoading(true);
    try {
      const { data } = await apiClient.get('/hot-keywords/ai', { params: { limit: 20 } });
      if (data.success) {
        setHotKeywords(data.items || []);
      }
    } catch (err) {
      console.error('无法获取热词数据', err);
    } finally {
      setHotKeywordsLoading(false);
    }
  };

  const fetchTagHeat = async () => {
    setTagHeatLoading(true);
    try {
      const { data } = await apiClient.get('/tag-heat', { params: { window_days: 7 } });
      if (data.success) {
        setTagHeatData(data.data || []);
      }
    } catch (err) {
      console.error('无法获取标签热度数据', err);
    } finally {
      setTagHeatLoading(false);
    }
  };

  useEffect(() => {
    fetchHotKeywords();
    fetchTagHeat();
  }, []);

  
  const globalProgress = pipelineState.isRunning 
    ? Math.min(100, Math.round(((Math.max(0, pipelineState.currentStep - 1)) * 100 + pipelineState.progress) / 6)) 
    : (pipelineState.status === 'completed' ? 100 : 0);

  if (loading && !stats) return <div className="text-center p-12"><Spin size="large" /></div>;

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-end mb-2">
        <div>
          <h2 className="text-2xl font-bold m-0 flex items-center gap-2">
            <DashboardOutlined className="text-blue-600" /> 
            AI 驱动科技资讯管理舱
          </h2>
          <p className="text-gray-500 mt-2">实时监控全网科技动态，大模型自动化解析、聚合与风控拦截</p>
        </div>
        <Button 
          type="primary" 
          icon={<ThunderboltOutlined />} 
          size="large"
          loading={pipelineState.isRunning}
          onClick={startPipeline}
          style={{ background: 'linear-gradient(to right, #2563eb, #4f46e5)', borderColor: 'transparent' }}
          className="shadow-md hover:shadow-lg transition-all"
        >
          {pipelineState.isRunning ? '正在全自动执行...' : '一键执行智能流水线'}
        </Button>
      </div>

      {/* 核心流水线监控区 */}
      <Card 
        title={<span className="font-semibold text-gray-700">实时流水线监控 (Pipeline Monitor)</span>} 
        bordered={false} 
        className="shadow-sm border border-blue-100"
        headStyle={{ borderBottom: '1px solid #f0f4f8', backgroundColor: '#f8fafc' }}
      >
        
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

        <Steps
          current={pipelineState.isRunning ? Math.max(0, pipelineState.currentStep - 1) : (pipelineState.status === 'completed' ? 7 : -1)}
          status={pipelineState.status === 'failed' ? 'error' : 'process'}
          className="py-4"
          items={[
            {
              title: '外网拉取',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">总库 {stats?.raw_data_count || 0} 篇</div>
                  {pipelineState.currentStep === 1 && pipelineState.isRunning && (
                    <div className="mt-2 w-full pr-4">
                      <Progress percent={pipelineState.progress} size="small" showInfo={false} strokeColor="#3b82f6" />
                      <div className="text-blue-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">✨</span> {pipelineState.stepInfo}</div>
                    </div>
                  )}
                </div>
              ),
              icon: <CloudDownloadOutlined className={pipelineState.currentStep === 1 && pipelineState.isRunning ? "text-blue-500 animate-bounce" : ""} />,
            },
            {
              title: '内容清洗去噪',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">过滤无关代码与广告</div>
                  {pipelineState.currentStep === 2 && pipelineState.isRunning && (
                    <div className="mt-2 w-full pr-4">
                      <Progress percent={pipelineState.progress} size="small" showInfo={false} strokeColor="#06b6d4" />
                      <div className="text-cyan-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">✨</span> {pipelineState.stepInfo}</div>
                    </div>
                  )}
                </div>
              ),
              icon: <FileSyncOutlined className={pipelineState.currentStep === 2 && pipelineState.isRunning ? "text-cyan-500 animate-pulse" : ""} />,
            },
            {
              title: '智能分类打标',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">分类打标 {stats?.first_round_count || 0} 篇</div>
                  {pipelineState.currentStep === 3 && pipelineState.isRunning && (
                    <div className="mt-2 w-full pr-4">
                      <Progress percent={pipelineState.progress} size="small" showInfo={false} strokeColor="#8b5cf6" />
                      <div className="text-indigo-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">🧠</span> {pipelineState.stepInfo}</div>
                    </div>
                  )}
                </div>
              ),
              icon: <TagOutlined className={pipelineState.currentStep === 3 && pipelineState.isRunning ? "text-indigo-500 animate-pulse" : ""} />,
            },
            {
              title: '二轮研报生成',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">生成深度报告 {stats?.second_round_count || 0} 份</div>
                  {pipelineState.currentStep === 4 && pipelineState.isRunning && (
                    <div className="mt-2 w-full pr-4">
                      <Progress percent={pipelineState.progress} size="small" showInfo={false} strokeColor="#a855f7" />
                      <div className="text-purple-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">📝</span> {pipelineState.stepInfo}</div>
                    </div>
                  )}
                </div>
              ),
              icon: <FileSyncOutlined className={pipelineState.currentStep === 4 && pipelineState.isRunning ? "text-purple-500 animate-pulse" : ""} />,
            },
            {
              title: '智能配图生成',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">生成相关封面配图</div>
                  {pipelineState.currentStep === 5 && pipelineState.isRunning && (
                    <div className="mt-2 w-full pr-4">
                      <Progress percent={pipelineState.progress} size="small" showInfo={false} strokeColor="#ec4899" />
                      <div className="text-pink-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">🎨</span> {pipelineState.stepInfo}</div>
                    </div>
                  )}
                </div>
              ),
              icon: <TagOutlined className={pipelineState.currentStep === 5 && pipelineState.isRunning ? "text-pink-500 animate-pulse" : ""} />,
            },
            {
              title: '大模型风控',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">机器拦截 {stats?.rejected || 0} 份</div>
                  {pipelineState.currentStep === 6 && pipelineState.isRunning && (
                    <div className="mt-2 w-full pr-4">
                      <Progress percent={pipelineState.progress} size="small" showInfo={false} strokeColor="#f59e0b" />
                      <div className="text-amber-500 mt-1 font-medium flex items-center gap-1"><span className="animate-pulse">🛡️</span> {pipelineState.stepInfo}</div>
                    </div>
                  )}
                </div>
              ),
              icon: <RobotOutlined className={pipelineState.currentStep === 6 && pipelineState.isRunning ? "text-amber-500 animate-pulse" : ""} />,
            },
            {
              title: '人工复核',
              description: (
                <div className="mt-2 text-xs">
                  <div className="text-gray-500">待审批 {stats?.pending_review || 0} 份</div>
                </div>
              ),
              icon: <SafetyCertificateOutlined />,
            },
          ]}
        />
        
        {pipelineState.isRunning && (
          <div className="mt-6 p-4 bg-slate-900 rounded-lg text-slate-300 font-mono text-xs max-h-40 overflow-y-auto shadow-inner border border-slate-700">
            {pipelineState.logs.length === 0 ? "初始化连接中..." : pipelineState.logs.map((l, i) => (
              <div key={i} className="mb-1 opacity-80">{l}</div>
            ))}
            <div className="animate-pulse text-blue-400 mt-2">_ 运行中...</div>
          </div>
        )}
      </Card>

      <Row gutter={16}>
        <Col span={16}>
          <Card 
            title="内容质量与风控漏斗" 
            bordered={false} 
            className="shadow-sm h-full"
          >
            <Row gutter={[16, 16]}>
              <Col span={8}>
                <div className="p-4 bg-red-50 rounded-lg border border-red-100 text-center transition-all hover:shadow-md">
                  <Statistic 
                    title={<span className="text-red-600 font-medium">风控拦截拒绝</span>} 
                    value={stats?.rejected || 0} 
                    valueStyle={{ color: '#cf1322', fontSize: '28px', fontWeight: 'bold' }} 
                  />
                  <div className="mt-2 text-xs text-red-400">大模型价值观/合规过滤</div>
                </div>
              </Col>
              <Col span={8}>
                <div className="p-4 bg-amber-50 rounded-lg border border-amber-100 text-center transition-all hover:shadow-md">
                  <Statistic 
                    title={<span className="text-amber-600 font-medium">人工待审队列</span>} 
                    value={stats?.pending_review || 0} 
                    valueStyle={{ color: '#d46b08', fontSize: '28px', fontWeight: 'bold' }} 
                  />
                  <div className="mt-2 text-xs text-amber-400">高价值内容待最终确认</div>
                </div>
              </Col>
              <Col span={8}>
                <div className="p-4 bg-green-50 rounded-lg border border-green-100 text-center transition-all hover:shadow-md">
                  <Statistic 
                    title={<span className="text-green-600 font-medium">安全通过产出</span>} 
                    value={stats?.approved || 0} 
                    valueStyle={{ color: '#3f8600', fontSize: '28px', fontWeight: 'bold' }} 
                  />
                  <div className="mt-2 text-xs text-green-400">高质科技研报沉淀</div>
                </div>
              </Col>
            </Row>
          </Card>
        </Col>
        <Col span={8}>
          <Card 
            title="智能化运营效能" 
            bordered={false} 
            className="shadow-sm h-full bg-gradient-to-br from-blue-50 to-indigo-50"
          >
            <Space direction="vertical" size="large" className="w-full">
              <div>
                <div className="flex justify-between items-center text-sm mb-1">
                  <div className="flex items-center gap-2">
                    <span className="text-gray-600">无效内容过滤率</span>
                    <span className="text-gray-400 text-xs">
                      ({stats?.raw_data_count ? stats.raw_data_count - (stats.first_round_count || 0) : 0} / {stats?.raw_data_count || 0} 篇)
                    </span>
                  </div>
                  <span className="font-bold text-blue-600">
                    {stats?.raw_data_count ? Math.round(((stats.raw_data_count - (stats.first_round_count || 0)) / stats.raw_data_count) * 100) : 0}%
                  </span>
                </div>
                <Progress percent={stats?.raw_data_count ? Math.round(((stats.raw_data_count - (stats.first_round_count || 0)) / stats.raw_data_count) * 100) : 0} showInfo={false} strokeColor="#3b82f6" />
              </div>
              
              <div>
                <div className="flex justify-between items-center text-sm mb-1">
                  <div className="flex items-center gap-2">
                    <span className="text-gray-600">机器风控拦截率</span>
                    <span className="text-gray-400 text-xs">
                      ({stats?.rejected || 0} / {stats?.second_round_count || 0} 份)
                    </span>
                  </div>
                  <span className="font-bold text-indigo-600">
                    {stats?.second_round_count ? Math.round((stats?.rejected / stats?.second_round_count) * 100) : 0}%
                  </span>
                </div>
                <Progress percent={stats?.second_round_count ? Math.round((stats?.rejected / stats?.second_round_count) * 100) : 0} showInfo={false} strokeColor="#6366f1" />
              </div>

              <Divider className="my-2 border-blue-200" />
              
              <div className="flex justify-between items-center">
                <span className="text-gray-500 text-sm">系统当前状态</span>
                <Tag color={pipelineState.isRunning ? "processing" : "success"} className="m-0 px-3 py-1 border-0">
                  {pipelineState.isRunning ? '大模型推理中...' : '监控值守中'}
                </Tag>
              </div>
            </Space>
          </Card>
        </Col>
      </Row>

      {/* AI 热词监控区 */}
      <Card
        title={
          <span className="font-semibold text-gray-700 flex items-center gap-2">
            <FireOutlined className="text-orange-500" />
            AI 热词监控
          </span>
        }
        bordered={false}
        className="shadow-sm border border-orange-100"
        headStyle={{ borderBottom: '1px solid #fff7ed', backgroundColor: '#fffbeb' }}
        extra={
          <Button
            icon={<ReloadOutlined />}
            size="small"
            loading={hotKeywordsLoading}
            onClick={fetchHotKeywords}
          >
            刷新
          </Button>
        }
      >
        {hotKeywordsLoading && hotKeywords.length === 0 ? (
          <div className="text-center py-8"><Spin /></div>
        ) : hotKeywords.length === 0 ? (
          <div className="text-center py-8 text-gray-400">暂无热词数据</div>
        ) : (
          <div className="flex flex-wrap gap-2">
            {hotKeywords.map((item: any, index: number) => {
              const heat = item.heat || item.score || Math.max(1, 100 - index);
              let color = 'default';
              if (heat >= 80) color = 'red';
              else if (heat >= 60) color = 'orange';
              else if (heat >= 40) color = 'gold';
              else if (heat >= 20) color = 'blue';
              else color = 'cyan';

              return (
                <Tooltip key={index} title={`热度: ${heat}`}>
                  <Tag
                    color={color}
                    className="text-sm px-3 py-1 cursor-pointer hover:opacity-80 transition-opacity"
                  >
                    {item.keyword}
                  </Tag>
                </Tooltip>
              );
            })}
          </div>
        )}
      </Card>

      {/* 一二级标签热度区 */}
      <Card
        title={
          <span className="font-semibold text-gray-700 flex items-center gap-2">
            <TagOutlined className="text-purple-500" />
            一二级标签热度
          </span>
        }
        bordered={false}
        className="shadow-sm border border-purple-100"
        headStyle={{ borderBottom: '1px solid #f3e8ff', backgroundColor: '#faf5ff' }}
        extra={
          <Button
            icon={<ReloadOutlined />}
            size="small"
            loading={tagHeatLoading}
            onClick={fetchTagHeat}
          >
            刷新
          </Button>
        }
      >
        {tagHeatLoading && tagHeatData.length === 0 ? (
          <div className="text-center py-8"><Spin /></div>
        ) : tagHeatData.length === 0 ? (
          <div className="text-center py-8 text-gray-400">暂无标签热度数据</div>
        ) : (
          <div className="space-y-4">
            {tagHeatData.map((item: any, index: number) => {
              const hotValue = parseInt(item.hotValue) || 0;
              const trend = item.hotTrend;
              let trendIcon = <MinusOutlined className="text-gray-400" />;
              let trendColor = 'text-gray-400';
              if (trend === '上升') {
                trendIcon = <RiseOutlined className="text-green-500" />;
                trendColor = 'text-green-500';
              } else if (trend === '下降') {
                trendIcon = <FallOutlined className="text-red-500" />;
                trendColor = 'text-red-500';
              }

              return (
                <div key={index} className="border border-gray-100 rounded-lg p-4 hover:shadow-sm transition-shadow">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <Tag color="purple" className="font-medium">{item.firstCateName}</Tag>
                      <span className="text-xs text-gray-400">{item.firstCateId}</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <Tooltip title={`热度值: ${hotValue}`}>
                        <span className="text-lg font-bold text-purple-600">{hotValue}</span>
                      </Tooltip>
                      <Tooltip title={`趋势: ${trend}`}>
                        <span className={`flex items-center gap-1 ${trendColor}`}>
                          {trendIcon}
                          <span className="text-xs">{trend}</span>
                        </span>
                      </Tooltip>
                    </div>
                  </div>
                  <p className="text-xs text-gray-500 mb-3">{item.firstCateDesc}</p>
                  {item.secondCateList && item.secondCateList.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {item.secondCateList.map((l2: any, l2Index: number) => (
                        <Tooltip key={l2Index} title={l2.secondCateDesc}>
                          <Tag color="blue" className="text-xs cursor-pointer hover:opacity-80">
                            {l2.secondCateName}
                          </Tag>
                        </Tooltip>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>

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
                    label={({name, percent}) => `${name} ${((percent || 0) * 100).toFixed(0)}%`}
                  >
                    {(stats?.category_stats || []).map((_: any, index: number) => (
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
    </div>
  );
}
