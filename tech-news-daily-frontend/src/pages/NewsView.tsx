import { useState, useEffect } from 'react';
import { Input, Tag, Spin, Empty, message, Modal, Pagination, Select } from 'antd';
import {
  SearchOutlined,
  TagOutlined,
  ClockCircleOutlined,
  UserOutlined,
  EyeOutlined,
  CheckCircleOutlined,
  SendOutlined,
} from '@ant-design/icons';
import apiClient from '../api/client';

interface Report {
  id: number;
  title: string;
  category_l1: string;
  content: string;
  tags: string;
  contact_name: string;
  status: string;
  is_pushed_to_oa: boolean;
  generated_time: string;
  image_path?: string;
  infographic_path?: string;
}

const CATEGORY_COLORS: Record<string, string> = {
  '模型演进': '#3b82f6',
  '智能体与自动化': '#8b5cf6',
  '硬件终端与具身智能': '#f97316',
  '行业应用解决方案': '#10b981',
  'AI安全': '#ef4444',
  '数据要素': '#06b6d4',
  '自智网络': '#eab308',
  '智算资源': '#ec4899',
};

function getCategoryColor(category: string) {
  return CATEGORY_COLORS[category] || '#64748b';
}

function formatTime(timeStr: string) {
  if (!timeStr) return '';
  try {
    const d = new Date(timeStr);
    return d.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  } catch {
    return timeStr;
  }
}

export default function NewsView() {
  const [data, setData] = useState<Report[]>([]);
  const [loading, setLoading] = useState(false);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(12);
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [selectedReport, setSelectedReport] = useState<Report | null>(null);

  const fetchReports = async (p = 1) => {
    setLoading(true);
    try {
      let url = `/reports?skip=${(p - 1) * pageSize}&limit=${pageSize}`;
      if (statusFilter === 'approved') url += '&status=approved';
      else if (statusFilter === 'pushed') url += '&status=pushed';
      if (searchText.trim()) url += `&keyword=${encodeURIComponent(searchText.trim())}`;
      const res = await apiClient.get(url);
      let items: Report[] = res.data.items;
      setData(items);
      setTotal(res.data.total);
      setPage(p);
    } catch {
      message.error('获取推文列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports(1);
  }, [statusFilter]);

  const handleSearch = () => {
    fetchReports(1);
  };

  return (
    <div className="min-h-full">
      {/* Header */}
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-xl font-bold m-0 text-slate-800">推文查看</h2>
        <div className="flex items-center gap-3">
          <Select
            value={statusFilter}
            onChange={v => setStatusFilter(v)}
            style={{ width: 140 }}
            options={[
              { value: 'all', label: '全部推文' },
              { value: 'approved', label: '已通过' },
              { value: 'pushed', label: '已推送OA' },
            ]}
          />
          <Input
            placeholder="搜索标题、内容、标签..."
            prefix={<SearchOutlined className="text-slate-400" />}
            value={searchText}
            onChange={e => {
              const v = e.target.value;
              setSearchText(v);
              if (!v.trim()) fetchReports(1);
            }}
            onPressEnter={handleSearch}
            style={{ width: 260 }}
            allowClear
          />
        </div>
      </div>

      {/* Card Grid */}
      {loading ? (
        <div className="flex justify-center items-center py-20">
          <Spin size="large" />
        </div>
      ) : data.length === 0 ? (
        <Empty description="暂无推文数据" className="py-20" />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
            {data.map(report => (
              <div
                key={report.id}
                onClick={() => setSelectedReport(report)}
                className="bg-white rounded-xl border border-slate-100 p-5 cursor-pointer
                  shadow-[0_4px_12px_rgba(0,0,0,0.04)]
                  hover:shadow-[0_8px_24px_rgba(0,0,0,0.08)]
                  hover:border-blue-200
                  transition-all duration-300
                  hover:-translate-y-0.5
                  flex flex-col"
              >
                {/* Category + Status */}
                <div className="flex items-center justify-between mb-3">
                  <span
                    className="px-2.5 py-1 rounded-md text-xs font-semibold text-white"
                    style={{ backgroundColor: getCategoryColor(report.category_l1) }}
                  >
                    {report.category_l1}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {report.status === 'approved' && (
                      <Tag color="green" className="m-0 text-xs border-0" icon={<CheckCircleOutlined />}>
                        已通过
                      </Tag>
                    )}
                    {report.is_pushed_to_oa && (
                      <Tag color="blue" className="m-0 text-xs border-0" icon={<SendOutlined />}>
                        已推送
                      </Tag>
                    )}
                    {report.status === 'pending' && (
                      <Tag color="orange" className="m-0 text-xs border-0">待审核</Tag>
                    )}
                    {report.status === 'rejected' && (
                      <Tag color="red" className="m-0 text-xs border-0">已拒绝</Tag>
                    )}
                  </div>
                </div>

                {/* Title */}
                <h3 className="text-sm font-bold text-slate-800 leading-snug mb-2 line-clamp-2">
                  {report.title}
                </h3>

                {/* Content Preview */}
                <p className="text-xs text-slate-500 leading-relaxed mb-3 line-clamp-3 flex-1">
                  {report.content}
                </p>

                {/* Tags */}
                {report.tags && (
                  <div className="flex items-center gap-1.5 mb-3 flex-wrap">
                    <TagOutlined className="text-slate-400" style={{ fontSize: 11 }} />
                    {report.tags.split(',').map((tag, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 bg-blue-50 text-blue-600 text-[10px] font-medium rounded-md"
                      >
                        {tag.trim()}
                      </span>
                    ))}
                  </div>
                )}

                {/* Footer: Source + Time */}
                <div className="flex items-center justify-between pt-3 border-t border-slate-50">
                  {report.contact_name ? (
                    <span className="flex items-center gap-1 text-[11px] text-slate-400">
                      <UserOutlined style={{ fontSize: 10 }} />
                      <span className="max-w-[120px] truncate">{report.contact_name}</span>
                    </span>
                  ) : (
                    <span />
                  )}
                  <span className="flex items-center gap-1 text-[11px] text-slate-400">
                    <ClockCircleOutlined style={{ fontSize: 10 }} />
                    {formatTime(report.generated_time)}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Pagination */}
          <div className="flex justify-center mt-8">
            <Pagination
              current={page}
              total={total}
              pageSize={pageSize}
              onChange={p => fetchReports(p)}
              showTotal={t => `共 ${t} 篇推文`}
            />
          </div>
        </>
      )}

      {/* Detail Modal */}
      <Modal
        open={!!selectedReport}
        onCancel={() => setSelectedReport(null)}
        footer={null}
        width={720}
        className="news-view-modal"
        styles={{
          body: { padding: 0 },
          header: { display: 'none' },
        }}
      >
        {selectedReport && (
          <div className="p-6">
            {/* Modal Header */}
            <div className="flex items-center gap-2 mb-4">
              <span
                className="px-3 py-1 rounded-md text-xs font-semibold text-white"
                style={{ backgroundColor: getCategoryColor(selectedReport.category_l1) }}
              >
                {selectedReport.category_l1}
              </span>
              {selectedReport.status === 'approved' && (
                <Tag color="green" icon={<CheckCircleOutlined />}>已通过</Tag>
              )}
              {selectedReport.is_pushed_to_oa && (
                <Tag color="blue" icon={<SendOutlined />}>已推送OA</Tag>
              )}
              {selectedReport.status === 'pending' && <Tag color="orange">待审核</Tag>}
              {selectedReport.status === 'rejected' && <Tag color="red">已拒绝</Tag>}
            </div>

            {/* Title */}
            <h2 className="text-xl font-bold text-slate-800 leading-snug mb-4">
              {selectedReport.title}
            </h2>

            {/* Meta */}
            <div className="flex items-center gap-4 text-xs text-slate-400 mb-5 pb-4 border-b border-slate-100">
              {selectedReport.contact_name && (
                <span className="flex items-center gap-1">
                  <UserOutlined />
                  {selectedReport.contact_name}
                </span>
              )}
              <span className="flex items-center gap-1">
                <ClockCircleOutlined />
                {formatTime(selectedReport.generated_time)}
              </span>
              <span className="flex items-center gap-1">
                <EyeOutlined />
                ID: {selectedReport.id}
              </span>
            </div>

            {/* Cover Image (Text-to-Image) */}
            {selectedReport.image_path && (
              <div className="mb-6 flex justify-center">
                <img 
                  src={`/static/images/${selectedReport.image_path.split('/').pop()}`} 
                  alt="封面配图" 
                  className="max-h-80 object-contain rounded-lg shadow-sm"
                  onError={(e) => {
                    (e.target as HTMLImageElement).style.display = 'none';
                  }}
                />
              </div>
            )}

            {/* Content */}
            <div className="text-sm text-slate-700 leading-7 whitespace-pre-line mb-5">
              {selectedReport.content}
            </div>

            {/* Infographic Image */}
            {selectedReport.infographic_path && (
              <div className="mb-6 flex justify-center border-t border-slate-100 pt-6">
                <img 
                  src={`/static/images/infographics/${selectedReport.infographic_path.split('/').pop()}`} 
                  alt="结构化配图" 
                  className="max-h-80 object-contain rounded-lg shadow-sm border border-slate-100"
                  onError={(e) => {
                    (e.target as HTMLImageElement).style.display = 'none';
                  }}
                />
              </div>
            )}

            {/* Tags */}
            {selectedReport.tags && (
              <div className="flex items-center gap-2 pt-4 border-t border-slate-100">
                <TagOutlined className="text-slate-400" />
                {selectedReport.tags.split(',').map((tag, i) => (
                  <span
                    key={i}
                    className="px-2.5 py-1 bg-blue-50 text-blue-600 text-xs font-medium rounded-md"
                  >
                    {tag.trim()}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
