import { Layout, Menu } from 'antd';
import {
  DashboardOutlined,
  CheckSquareOutlined,
  ReadOutlined,
  LogoutOutlined,
} from '@ant-design/icons';
import { useNavigate, useLocation, Outlet } from 'react-router-dom';
import { useAuthStore } from '../store/useAuthStore';

const { Header, Sider, Content } = Layout;

export default function MainLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const logout = useAuthStore((state) => state.logout);

  const handleMenuClick = ({ key }: { key: string }) => {
    if (key === 'logout') {
      logout();
      navigate('/tech-news/app/login');
    } else {
      navigate(key);
    }
  };

  const menuItems = [
    { key: '/dashboard', icon: <DashboardOutlined />, label: '数据看板' },
    { key: '/reports', icon: <CheckSquareOutlined />, label: '推文审核' },
    { key: '/news-view', icon: <ReadOutlined />, label: '推文查看' },
    { type: 'divider' },
    { key: 'logout', icon: <LogoutOutlined />, label: '退出登录' },
  ];

  const currentKey = location.pathname || '/dashboard';

  return (
    <Layout className="min-h-screen">
      <Sider theme="light" className="border-r border-gray-200">
        <div className="h-16 flex items-center justify-center font-bold text-lg text-blue-600 border-b border-gray-100">
          Tech News Admin
        </div>
        <Menu
          mode="inline"
          selectedKeys={[currentKey]}
          items={menuItems as any}
          onClick={handleMenuClick}
          className="border-r-0"
        />
      </Sider>
      <Layout>
        <Header className="bg-white border-b border-gray-200 px-6 flex items-center">
          <h2 className="text-xl font-semibold m-0">工作台</h2>
        </Header>
        <Content className="p-6 bg-gray-50 overflow-auto">
          <div className="bg-white p-6 rounded-lg min-h-full shadow-sm">
            <Outlet />
          </div>
        </Content>
      </Layout>
    </Layout>
  );
}
