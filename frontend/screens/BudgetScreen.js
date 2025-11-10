import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, FlatList, TextInput, Pressable, ActivityIndicator } from 'react-native';
import axios from 'axios';
import theme from '../theme';

const API_BASE = process.env.EXPO_PUBLIC_API_BASE || 'http://127.0.0.1:8000';

export default function BudgetScreen() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({ category: '', amount: '', period: 'monthly', note: '' });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await axios.get(`${API_BASE}/budgets`, { params: { user_id: 1 } });
      setItems(resp.data.items || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const onCreate = async () => {
    if (!form.category || !form.amount) return;
    setSubmitting(true);
    try {
      await axios.post(`${API_BASE}/budgets`, { user_id: 1, category: form.category, amount: parseFloat(form.amount), period: form.period, note: form.note });
      setForm({ category: '', amount: '', period: 'monthly', note: '' });
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  const onDelete = async (id) => {
    try {
      await axios.delete(`${API_BASE}/budgets/${id}`);
      await load();
    } catch (e) { setError(e.message); }
  };

  const renderItem = ({ item }) => (
    <View style={styles.card}>
      <View style={{flex:1}}>
        <Text style={styles.cardTitle}>{item.category}</Text>
        <Text style={styles.cardSub}>{item.period} · {item.note || '—'}</Text>
      </View>
      <View style={{alignItems:'flex-end'}}>
        <Text style={styles.cardAmount}>{item.amount.toFixed(2)}</Text>
        <Pressable style={styles.deleteBtn} onPress={() => onDelete(item.id)}>
          <Text style={styles.deleteText}>删除</Text>
        </Pressable>
      </View>
    </View>
  );

  return (
    <View style={styles.container}>
      <Text style={styles.header}>预算管理</Text>
      {error && <Text style={styles.error}>错误: {error}</Text>}

      <View style={styles.form}>
        <TextInput style={styles.input} placeholder="类别 (如: 餐饮)" value={form.category} onChangeText={(t)=>setForm({...form, category:t})} />
        <TextInput style={styles.input} placeholder="金额" keyboardType="numeric" value={form.amount} onChangeText={(t)=>setForm({...form, amount:t})} />
        <TextInput style={styles.input} placeholder="周期 (monthly/week/term)" value={form.period} onChangeText={(t)=>setForm({...form, period:t})} />
        <TextInput style={styles.input} placeholder="备注 (可选)" value={form.note} onChangeText={(t)=>setForm({...form, note:t})} />
        <Pressable style={[styles.submitBtn, (submitting||!form.category||!form.amount)&&{opacity:.6}]} onPress={onCreate} disabled={submitting||!form.category||!form.amount}>
          <Text style={styles.submitText}>{submitting? '提交中...' : '新增预算'}</Text>
        </Pressable>
      </View>

      {loading ? (
        <View style={{alignItems:'center', marginTop:12}}>
          <ActivityIndicator color={theme.primary} />
        </View>
      ) : (
        <FlatList data={items} keyExtractor={i=>String(i.id)} renderItem={renderItem} ItemSeparatorComponent={()=> <View style={{height:10}}/>} />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex:1, backgroundColor: theme.bg, paddingHorizontal: 16, paddingTop: 12 },
  header: { fontSize: 20, fontWeight: '700', color: theme.text, marginBottom: 12 },
  error: { color:'#ff6b6b', marginBottom: 8 },
  form: { backgroundColor: theme.chipBg, borderRadius: 12, padding: 12, marginBottom: 14 },
  input: { backgroundColor: '#1f1f1f', color: theme.text, paddingHorizontal: 10, paddingVertical: 8, borderRadius: 8, borderWidth: 1, borderColor: theme.border, marginBottom: 8 },
  submitBtn: { backgroundColor: theme.primary, borderRadius: 10, paddingVertical: 10, alignItems: 'center' },
  submitText: { color: '#fff', fontWeight: '700' },
  card: { flexDirection:'row', backgroundColor: theme.chipBg, borderRadius: 12, padding: 12 },
  cardTitle: { fontSize: 16, color: theme.text, fontWeight: '700' },
  cardSub: { fontSize: 12, color: theme.muted, marginTop: 2 },
  cardAmount: { fontSize: 16, color: theme.text, fontWeight: '700' },
  deleteBtn: { marginTop: 6, paddingHorizontal: 10, paddingVertical: 6, backgroundColor: '#2b2b2b', borderRadius: 8 },
  deleteText: { color: '#ff7676', fontWeight: '600' }
});
