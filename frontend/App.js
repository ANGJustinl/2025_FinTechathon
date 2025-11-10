import React from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { Ionicons } from '@expo/vector-icons';
import theme from './theme';

// 导入我们新创建的屏幕组件
import ChatScreen from './screens/ChatScreen';
import TransactionsScreen from './screens/TransactionsScreen';
import AnalysisScreen from './screens/AnalysisScreen';
import BudgetScreen from './screens/BudgetScreen';

const Tab = createBottomTabNavigator();

export default function App() {
  return (
    <NavigationContainer>
      <Tab.Navigator
        screenOptions={({ route }) => ({
          tabBarIcon: ({ focused, color, size }) => {
            let iconName;

            if (route.name === '对话') {
              iconName = focused ? 'chatbubbles' : 'chatbubbles-outline';
            } else if (route.name === '明细') {
              iconName = focused ? 'list' : 'list-outline';
            } else if (route.name === '分析') {
              iconName = focused ? 'pie-chart' : 'pie-chart-outline';
            } else if (route.name === '预算') {
              iconName = focused ? 'wallet' : 'wallet-outline';
            }

            return <Ionicons name={iconName} size={size} color={color} />;
          },
          tabBarActiveTintColor: theme.tabIconActive,
          tabBarInactiveTintColor: theme.tabIconInactive,
          tabBarStyle: {
            backgroundColor: theme.tabBarBg,
            borderTopColor: theme.border,
          },
          headerShown: false, // 我们在每个屏幕内部自己管理头部，所以隐藏默认的
        })}
      >
        <Tab.Screen name="对话" component={ChatScreen} />
        <Tab.Screen name="明细" component={TransactionsScreen} />
        <Tab.Screen name="分析" component={AnalysisScreen} />
        <Tab.Screen name="预算" component={BudgetScreen} />
      </Tab.Navigator>
    </NavigationContainer>
  );
}
