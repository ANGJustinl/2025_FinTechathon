import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, ActivityIndicator, FlatList, Dimensions } from 'react-native';
import axios from 'axios';
import theme from '../theme';

const API_BASE = process.env.EXPO_PUBLIC_API_BASE || 'http://127.0.0.1:8000';

export default function AnalysisScreen() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true); setError(null);
    try {
      const resp = await axios.get(`${API_BASE}/analysis/overview`, { params: { user_id: 1 } });
      setData(resp.data);
    } catch (e) {
      setError(e.message);
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const width = Dimensions.get('window').width;
  const isWide = width >= 900;

  const maxVal = data?.categories?.reduce((m,c)=> Math.max(m, c.total), 0) || 1;

  const Bar = ({ label, value }) => {
    const pct = (value / maxVal) * 100;
    return (
      <View style={styles.barRow}>
        <Text style={styles.barLabel}>{label}</Text>
        <View style={styles.barTrack}>
          <View style={[styles.barFill,{ width: pct+'%' }]} />
        </View>
        <Text style={styles.barValue}>{value.toFixed(2)}</Text>
      </View>
    );
  };

  const Trend = () => (
    <View style={styles.trendBox}>
      <Text style={styles.sectionTitle}>最近7天支出趋势</Text>
      <View style={styles.trendRow}>
        {data.trend.map(d => {
          const hMax = 80;
            const h = (d.total / (maxVal||1)) * hMax;
            return (
              <View key={d.date} style={styles.trendCol}>
                <View style={[styles.trendBar,{ height: h }]} />
                <Text style={styles.trendDate}>{d.date.slice(5)}</Text>
                <Text style={styles.trendAmt}>{d.total.toFixed(0)}</Text>
              </View>
            );
        })}
      </View>
    </View>
  );

  if (loading && !data) {
    return <View style={styles.container}><ActivityIndicator color={theme.primary} /><Text style={styles.loading}>加载中...</Text></View>;
  }

  if (error) {
    return <View style={styles.container}><Text style={styles.error}>错误: {error}</Text></View>;
  }

  if (!data) {
    return <View style={styles.container}><Text style={styles.empty}>暂无数据，请先记录几笔消费。</Text></View>;
  }

  return (
    <View style={[styles.container, isWide && styles.containerWide]}>
      <View style={styles.leftPane}>
        <Text style={styles.header}>消费概览</Text>
        <Text style={styles.metric}>总支出：<Text style={styles.metricValue}>{data.total_spend.toFixed(2)}</Text></Text>
        <Text style={styles.metric}>日均支出：<Text style={styles.metricValue}>{data.avg_daily.toFixed(2)}</Text></Text>
        <Text style={styles.sectionTitle}>按类别支出</Text>
        <View style={styles.barList}>
          {data.categories.map(c => <Bar key={c.category} label={c.category} value={c.total} />)}
        </View>
      </View>
      <View style={styles.rightPane}>
        <Trend />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex:1, backgroundColor: theme.bg, padding:16 },
  containerWide: { flexDirection: 'row' },
  leftPane: { flex:1 },
  rightPane: { flex:1, marginTop:24 },
  header: { fontSize:22, fontWeight:'700', color: theme.text, marginBottom:8 },
  metric: { fontSize:14, color: theme.muted, marginTop:2 },
  metricValue: { color: theme.primary, fontWeight:'700' },
  sectionTitle: { fontSize:16, fontWeight:'600', color: theme.text, marginTop:14, marginBottom:6 },
  barList: { marginTop:4 },
  barRow: { flexDirection:'row', alignItems:'center', marginBottom:8 },
  barLabel: { width:70, fontSize:12, color: theme.muted },
  barTrack: { flex:1, height:10, backgroundColor:'#222', borderRadius:6, overflow:'hidden', marginRight:8 },
  barFill: { height:'100%', backgroundColor: theme.primary, borderRadius:6 },
  barValue: { width:60, fontSize:12, textAlign:'right', color: theme.text },
  trendBox: { backgroundColor: theme.chipBg, borderRadius: 14, padding:14 },
  trendRow: { flexDirection:'row', justifyContent:'space-between', marginTop:8 },
  trendCol: { alignItems:'center', flex:1 },
  trendBar: { width:14, backgroundColor: theme.primary, borderRadius:4, marginBottom:4 },
  trendDate: { fontSize:10, color: theme.muted },
  trendAmt: { fontSize:10, color: theme.text },
  loading: { marginTop:8, color: theme.muted },
  error: { color:'#ff6b6b' },
  empty: { color: theme.muted },
});
