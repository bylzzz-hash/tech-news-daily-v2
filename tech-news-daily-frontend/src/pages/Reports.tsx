import { useState, useEffect } from 'react';
import { Table, Tag, Button, Space, message, Modal, Drawer, Divider, Alert } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
  ExclamationCircleOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  SendOutlined,
  RobotOutlined,
  UserOutlined,
  EyeOutlined,
  FileTextOutlined,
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
  source_meta: number[] | null;
  llm_review_result: string | null;
  llm_review_reason: string | null;
  image_path: string | null;
  infographic_path?: string;
}

function isAiRejected(record: Report) {
  return record.status === 'rejected' && record.llm_review_result === 'fail';
}

function StatusTag({ record }: { record: Report }) {
  if (record.status === 'approved') {
    return <Tag color="green" icon={<CheckCircleOutlined />}>已通过</Tag>;
  }
  if (record.status === 'rejected') {
    if (isAiRejected(record)) {
      return <Tag color="volcano" icon={<RobotOutlined />}>AI 拒绝</Tag>;
    }
    return <Tag color="red" icon={<CloseCircleOutlined />}>人工拒绝</Tag>;
  }
  if (record.llm_review_result === 'pass') {
    return <Tag color="orange" icon={<UserOutlined />}>待人工审核</Tag>;
  }
  return <Tag color="orange">待审核</Tag>;
}

export default function Reports() {
  const [data, setData] = useState<Report[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);
  const [batchLoading, setBatchLoading] = useState(false);
  const [pushLoading, setPushLoading] = useState(false);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });

  // 详情抽屉
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeReport, setActiveReport] = useState<Report | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);

  const fetchReports = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const res = await apiClient.get(`/reports?skip=${(page - 1) * pageSize}&limit=${pageSize}`);
      setData(res.data.items);
      setPagination(prev => ({ ...prev, current: page, total: res.data.total, pageSize }));
      setSelectedRowKeys([]);
    } catch {
      message.error('获取报告列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports(1);
  }, []);

  const openDetail = (record: Report) => {
    setActiveReport(record);
    setDrawerOpen(true);
  };

  // 抽屉内审核操作
  const handleDrawerReview = async (action: 'approve' | 'reject') => {
    if (!activeReport) return;
    const isOverride = isAiRejected(activeReport);
    const confirmTitle = isOverride && action === 'approve'
      ? '该报告已被 AI 拒绝，确认人工复核通过吗？'
      : action === 'approve' ? '确认通过该报告吗？' : '确认拒绝该报告吗？';

    Modal.confirm({
      title: confirmTitle,
      icon: <ExclamationCircleOutlined />,
      content: isOverride && action === 'approve' ? '通过后将覆盖 AI 审核结果' : undefined,
      onOk: async () => {
        setReviewLoading(true);
        try {
          await apiClient.put(`/reports/${activeReport.id}/review`, { action });
          message.success(action === 'approve' ? '已通过' : '已拒绝');
          setDrawerOpen(false);
          fetchReports(pagination.current, pagination.pageSize);
        } catch {
          message.error('操作失败');
        } finally {
          setReviewLoading(false);
        }
      }
    });
  };

  // 表格行内快捷审核
  const handleQuickReview = async (id: number, action: 'approve' | 'reject') => {
    Modal.confirm({
      title: action === 'approve' ? '确认通过该报告吗？' : '确认拒绝该报告吗？',
      icon: <ExclamationCircleOutlined />,
      onOk: async () => {
        try {
          await apiClient.put(`/reports/${id}/review`, { action });
          message.success(action === 'approve' ? '已通过' : '已拒绝');
          fetchReports(pagination.current, pagination.pageSize);
        } catch {
          message.error('操作失败');
        }
      }
    });
  };

  const handleBatchApprove = () => {
    const pendingIds = selectedRowKeys.filter(key => {
      const report = data.find(r => r.id === key);
      return report && report.status === 'pending';
    });
    if (pendingIds.length === 0) {
      message.warning('请选择待审核的报告');
      return;
    }
    Modal.confirm({
      title: `确认批量通过 ${pendingIds.length} 篇报告吗？`,
      icon: <ExclamationCircleOutlined />,
      onOk: async () => {
        setBatchLoading(true);
        try {
          await Promise.all(
            pendingIds.map(id => apiClient.put(`/reports/${id}/review`, { action: 'approve' }))
          );
          message.success(`已批量通过 ${pendingIds.length} 篇报告`);
          fetchReports(pagination.current, pagination.pageSize);
        } catch {
          message.error('批量通过失败');
        } finally {
          setBatchLoading(false);
        }
      }
    });
  };

  const handlePushToOA = () => {
    Modal.confirm({
      title: '确认推送所有已通过的报告到 OA 吗？',
      icon: <SendOutlined />,
      content: '将推送所有已审核通过但尚未推送的报告',
      onOk: async () => {
        setPushLoading(true);
        try {
          const res = await apiClient.post('/reports/push-oa');
          const { pushed_count, mode } = res.data;
          if (pushed_count === 0) {
            message.info('没有待推送的报告');
          } else {
            message.success(`已推送 ${pushed_count} 篇报告${mode === 'local' ? '（本地模式，已生成 JSON）' : ''}`);
          }
          fetchReports(pagination.current, pagination.pageSize);
        } catch {
          message.error('推送 OA 失败');
        } finally {
          setPushLoading(false);
        }
      }
    });
  };

  const columns: ColumnsType<Report> = [
    { title: 'ID', dataIndex: 'id', width: 55 },
    {
      title: '报告标题',
      dataIndex: 'title',
      width: 260,
      render: (title, record) => (
        <button
          className="text-left text-blue-600 hover:text-blue-800 hover:underline font-medium leading-snug"
          onClick={() => openDetail(record)}
        >
          {title}
        </button>
      )
    },
    {
      title: '分类',
      dataIndex: 'category_l1',
      width: 110,
      render: (cat) => <Tag color="blue">{cat}</Tag>
    },
    {
      title: '标签',
      dataIndex: 'tags',
      width: 110,
      render: (tags) => tags ? <Tag color="cyan">{tags}</Tag> : '-'
    },
    {
      title: '来源',
      dataIndex: 'contact_name',
      width: 130,
      ellipsis: true,
      render: (name) => name || '-'
    },
    {
      title: <span><RobotOutlined className="mr-1 text-purple-500" />AI 审核</span>,
      key: 'llm_review',
      width: 120,
      render: (_, record) => {
        if (!record.llm_review_result) return <Tag color="default">-</Tag>;
        if (record.llm_review_result === 'pass') {
          return <Tag color="green" icon={<CheckCircleOutlined />}>通过</Tag>;
        }
        return (
          <Tag
            color="volcano"
            icon={<CloseCircleOutlined />}
            className="cursor-pointer"
            onClick={() => openDetail(record)}
          >
            拒绝（查看原因）
          </Tag>
        );
      }
    },
    {
      title: <span><UserOutlined className="mr-1 text-blue-500" />人工审核</span>,
      key: 'status',
      width: 130,
      render: (_, record) => <StatusTag record={record} />
    },
    {
      title: 'OA推送',
      dataIndex: 'is_pushed_to_oa',
      width: 85,
      render: (v) => v ? <Tag color="blue">已推送</Tag> : <Tag color="default">未推送</Tag>
    },
    {
      title: '操作',
      key: 'action',
      width: 170,
      render: (_, record) => {
        if (isAiRejected(record)) {
          return (
            <Space size="small">
              <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>
                查看
              </Button>
              <Button
                size="small"
                icon={<UserOutlined />}
                onClick={() => handleQuickReview(record.id, 'approve')}
                style={{ borderColor: '#7c3aed', color: '#7c3aed' }}
              >
                复核通过
              </Button>
            </Space>
          );
        }
        return (
          <Space size="small">
            <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>
              查看
            </Button>
            <Button
              type="primary"
              size="small"
              disabled={record.status !== 'pending'}
              onClick={() => handleQuickReview(record.id, 'approve')}
            >
              通过
            </Button>
            <Button
              danger
              size="small"
              disabled={record.status !== 'pending'}
              onClick={() => handleQuickReview(record.id, 'reject')}
            >
              拒绝
            </Button>
          </Space>
        );
      },
    },
  ];

  const rowSelection = {
    selectedRowKeys,
    onChange: (keys: React.Key[]) => setSelectedRowKeys(keys),
  };

  const canAct = activeReport && (activeReport.status === 'pending' || isAiRejected(activeReport));

  return (
    <div>
      {/* 页头 */}
      <div className="flex justify-between items-center mb-4">
        <div>
          <h2 className="text-xl font-bold m-0">推文审核</h2>
          <p className="text-gray-400 text-sm mt-1 mb-0">
            点击标题或「查看」按钮可展开全文进行审核
          </p>
        </div>
        <Space>
          <Button
            type="primary"
            loading={batchLoading}
            disabled={selectedRowKeys.length === 0}
            onClick={handleBatchApprove}
          >
            批量通过 {selectedRowKeys.length > 0 ? `(${selectedRowKeys.length})` : ''}
          </Button>
          <Button
            type="primary"
            icon={<SendOutlined />}
            loading={pushLoading}
            onClick={handlePushToOA}
            style={{ backgroundColor: '#52c41a', borderColor: '#52c41a' }}
          >
            推送到 OA
          </Button>
        </Space>
      </div>

      {/* 表格 */}
      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        rowSelection={rowSelection}
        scroll={{ x: 1300 }}
        rowClassName={(record) =>
          isAiRejected(record) ? 'bg-purple-50' :
          record.status === 'pending' ? 'bg-orange-50' : ''
        }
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showTotal: (total) => `共 ${total} 篇`,
          onChange: (page, pageSize) => fetchReports(page, pageSize)
        }}
      />

      {/* 内容详情抽屉 */}
      <Drawer
        title={
          <div className="flex items-center gap-2">
            <FileTextOutlined className="text-blue-500" />
            <span>推文详情审核</span>
            {activeReport && <StatusTag record={activeReport} />}
          </div>
        }
        placement="right"
        width={620}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        footer={
          canAct ? (
            <div className="flex justify-end gap-2 py-1">
              {isAiRejected(activeReport!) ? (
                <>
                  <span className="text-gray-400 text-sm self-center mr-2">
                    AI 已拒绝，可人工复核覆盖
                  </span>
                  <Button
                    loading={reviewLoading}
                    onClick={() => handleDrawerReview('reject')}
                  >
                    维持拒绝
                  </Button>
                  <Button
                    type="primary"
                    loading={reviewLoading}
                    icon={<UserOutlined />}
                    onClick={() => handleDrawerReview('approve')}
                    style={{ backgroundColor: '#7c3aed', borderColor: '#7c3aed' }}
                  >
                    人工复核通过
                  </Button>
                </>
              ) : (
                <>
                  <Button
                    danger
                    loading={reviewLoading}
                    icon={<CloseCircleOutlined />}
                    onClick={() => handleDrawerReview('reject')}
                  >
                    拒绝
                  </Button>
                  <Button
                    type="primary"
                    loading={reviewLoading}
                    icon={<CheckCircleOutlined />}
                    onClick={() => handleDrawerReview('approve')}
                  >
                    通过
                  </Button>
                </>
              )}
            </div>
          ) : null
        }
      >
        {activeReport && (
          <div className="space-y-4">
            {/* AI 审核结果提示 */}
            {activeReport.llm_review_result === 'fail' && (
              <Alert
                type="error"
                icon={<RobotOutlined />}
                showIcon
                message="AI 审核拒绝"
                description={
                  <div>
                    <span className="font-medium">拒绝原因：</span>
                    {activeReport.llm_review_reason || '未提供原因'}
                  </div>
                }
              />
            )}
            {activeReport.llm_review_result === 'pass' && (
              <Alert
                type="success"
                icon={<RobotOutlined />}
                showIcon
                message="AI 审核通过"
                description="大模型内容审核未发现违规内容，请人工确认"
              />
            )}

            {/* 基本信息 */}
            <div>
              <div className="text-xs text-gray-400 mb-1">标题</div>
              <div className="text-base font-semibold text-gray-800 leading-snug">
                {activeReport.title}
              </div>
            </div>

            <div className="flex gap-6 flex-wrap">
              <div>
                <div className="text-xs text-gray-400 mb-1">分类</div>
                <Tag color="blue">{activeReport.category_l1}</Tag>
              </div>
              <div>
                <div className="text-xs text-gray-400 mb-1">标签</div>
                {activeReport.tags ? <Tag color="cyan">{activeReport.tags}</Tag> : <span className="text-gray-400">-</span>}
              </div>
              <div>
                <div className="text-xs text-gray-400 mb-1">来源</div>
                <span className="text-sm text-gray-600">{activeReport.contact_name || '-'}</span>
              </div>
              <div>
                <div className="text-xs text-gray-400 mb-1">生成时间</div>
                <span className="text-sm text-gray-600">{activeReport.generated_time}</span>
              </div>
            </div>

            <Divider className="my-3" />

            {/* 正文内容 */}
            <div>
              <div className="text-xs text-gray-400 mb-2 flex items-center gap-1">
                <FileTextOutlined />
                正文内容
              </div>
              <div
                className="bg-gray-50 rounded-lg p-4 text-sm text-gray-800 leading-7 border border-gray-100"
                style={{ whiteSpace: 'pre-wrap', minHeight: 200 }}
              >
                {activeReport.image_path && (
                  <div className="mb-4 flex justify-center">
                    <img 
                      src={`/static/images/${activeReport.image_path.split('/').pop()}`} 
                      alt="封面配图" 
                      className="rounded-md shadow-sm max-h-64 object-contain" 
                      onError={(e) => {
                        (e.target as HTMLImageElement).style.display = 'none';
                      }}
                    />
                  </div>
                )}
                {activeReport.content || '（无内容）'}
                {activeReport.infographic_path && (
                  <div className="mt-6 pt-6 border-t border-gray-200 flex justify-center">
                    <img 
                      src={`/static/images/infographics/${activeReport.infographic_path.split('/').pop()}`} 
                      alt="结构化配图" 
                      className="rounded-md shadow-sm max-h-64 object-contain border border-gray-100" 
                      onError={(e) => {
                        (e.target as HTMLImageElement).style.display = 'none';
                      }}
                    />
                  </div>
                )}
              </div>
              <div className="text-right text-xs text-gray-400 mt-1">
                共 {activeReport.content?.length ?? 0} 字
              </div>
            </div>

            {/* 已审核状态提示 */}
            {activeReport.status === 'approved' && (
              <Alert type="success" icon={<CheckCircleOutlined />} showIcon message="该报告已通过人工审核" />
            )}
            {activeReport.status === 'rejected' && !isAiRejected(activeReport) && (
              <Alert type="error" icon={<CloseCircleOutlined />} showIcon message="该报告已被人工拒绝" />
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
