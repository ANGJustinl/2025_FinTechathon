import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, FlatList, RefreshControl, ActivityIndicator } from 'react-native';
import axios from 'axios';
import theme from '../theme';

const API_BASE = process.env.EXPO_PUBLIC_API_BASE || 'http://127.0.0.1:8000';

export default function TransactionsScreen() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await axios.get(`${API_BASE}/transactions`, { params: { user_id: 1, limit: 100 } });
      setItems(resp.data.items || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchData();
    setRefreshing(false);
  };

  const renderItem = ({ item }) => (
    <View style={styles.row}>
      <View style={styles.rowLeft}>
        <Text style={styles.amount}>
          {item.direction === 'expense' ? '-' : '+'}{item.amount.toFixed(2)}
        </Text>
        <Text style={styles.category}>{item.category}{item.sub_type ? ` · ${item.sub_type}` : ''}</Text>
        {item.description && <Text style={styles.desc}>{item.description}</Text>}
      </View>
      <View style={styles.rowRight}>
        <Text style={styles.date}>{new Date(item.created_at).toLocaleDateString()}</Text>
      </View>
    </View>
  );

  if (loading && items.length === 0) {
    return (
      <View style={[styles.container, styles.center]}>
        <ActivityIndicator color={theme.primary} />
        <Text style={styles.loadingText}>加载中...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <Text style={styles.header}>交易明细</Text>
      {error && <Text style={styles.error}>错误: {error}</Text>}
      <FlatList
        data={items}
        keyExtractor={(item) => String(item.id)}
        renderItem={renderItem}
        ItemSeparatorComponent={() => <View style={styles.sep} />}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={theme.primary} />}
        ListEmptyComponent={!loading && <Text style={styles.empty}>暂无记录，快去记一笔吧！</Text>}
        contentContainerStyle={items.length === 0 && { flex: 1, justifyContent: 'center' }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: theme.bg, paddingHorizontal: 16, paddingTop: 12 },
  center: { alignItems: 'center' },
  header: { fontSize: 20, fontWeight: '700', color: theme.text, marginBottom: 12 },
  error: { color: '#ff6b6b', marginBottom: 8 },
  row: { flexDirection: 'row', paddingVertical: 10, paddingHorizontal: 8, borderRadius: 10, backgroundColor: theme.chipBg },
  rowLeft: { flex: 1 },
  rowRight: { justifyContent: 'center', alignItems: 'flex-end' },
  amount: { fontSize: 16, fontWeight: '700', color: theme.text },
  category: { fontSize: 13, color: theme.muted, marginTop: 2 },
  desc: { fontSize: 12, color: theme.text, marginTop: 2 },
  date: { fontSize: 11, color: theme.muted },
  sep: { height: 8 },
  empty: { textAlign: 'center', color: theme.muted },
  loadingText: { marginTop: 8, color: theme.muted }
});
