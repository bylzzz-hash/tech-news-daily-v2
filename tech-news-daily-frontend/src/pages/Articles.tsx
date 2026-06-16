import { useState, useEffect } from 'react';
import { Table, Tag, message } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import apiClient from '../api/client';

interface Article {
  id: number;
  title: string;
  source_name: string;
  category_l1: string;
  tags: string;
  summary: string;
  created_at: string;
}

export default function Articles() {
  const [data, setData] = useState<Article[]>([]);
  const [loading, setLoading] = useState(false);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });

  const fetchArticles = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const res = await apiClient.get(`/articles?skip=${(page - 1) * pageSize}&limit=${pageSize}`);
      setData(res.data.items);
      setPagination({ ...pagination, current: page, total: res.data.total, pageSize });
    } catch (err) {
      message.error('获取文章列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchArticles(1);
  }, []);

  const columns: ColumnsType<Article> = [
    { title: 'ID', dataIndex: 'id', width: 60 },
    { title: '标题', dataIndex: 'title', width: 300, ellipsis: true },
    { title: '来源', dataIndex: 'source_name', width: 150 },
    { 
      title: '一级分类', 
      dataIndex: 'category_l1', 
      width: 150,
      render: (cat) => <Tag color="blue">{cat}</Tag> 
    },
    { 
      title: '标签', 
      dataIndex: 'tags',
      render: (tagsStr) => {
        if (!tagsStr) return '-';
        const tags = tagsStr.split(',').slice(0, 3);
        return tags.map((t: string) => <Tag key={t} color="cyan">{t}</Tag>);
      }
    },
    { title: '抓取时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-bold m-0">一轮分析结果 (单篇文章分类打标)</h2>
      </div>
      <Table 
        columns={columns} 
        dataSource={data} 
        rowKey="id" 
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          onChange: (page, pageSize) => fetchArticles(page, pageSize)
        }}
      />
    </div>
  );
}
