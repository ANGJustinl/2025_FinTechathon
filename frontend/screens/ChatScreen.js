import React, { useRef, useState, useEffect } from 'react';
import { SafeAreaView, View, Text, TextInput, Pressable, FlatList, StyleSheet, Dimensions } from 'react-native';
import Markdown from 'react-native-markdown-display';
import axios from 'axios';
import theme from '../theme';

const API_BASE = process.env.EXPO_PUBLIC_API_BASE || 'http://127.0.0.1:8000';

// 将原 App.js 的核心聊天逻辑移到这里
export default function ChatScreen() {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [agents, setAgents] = useState([]);
  const [selectedAgent, setSelectedAgent] = useState(null); // 现在仅用于UI高亮
  const listRef = useRef(null);

  useEffect(() => {
    // 获取可用agent列表用于UI展示
    axios.get(`${API_BASE}/agents`).then(r => {
        const filteredAgents = r.data.agents.filter(agent => agent !== 'workflow');
        setAgents(filteredAgents);
    }).catch(()=>{
        console.error("Failed to fetch agents list.");
    });
  }, []);

  const send = async () => {
    if (!input.trim()) return;
    setLoading(true);
    const ts = new Date().toISOString();
    const userMsg = { role: 'user', content: input, ts };
    setMessages(prev => [...prev, userMsg]);
    setInput(''); // 清空输入框

    try {
      const resp = await axios.post(`${API_BASE}/chat/workflow`, { 
        input: userMsg.content, 
        user_id: 1 // 假设用户ID为1
      });
      
      const agentName = resp.data.agent || 'workflow';
      const botMsg = { 
        role: agentName, 
        content: resp.data.output, 
        ts: new Date().toISOString() 
      };
      setMessages(prev => [...prev, botMsg]);
      
      if (agents.includes(agentName)) {
          setSelectedAgent(agentName);
      }

    } catch (e) {
      const errorMsg = e.response?.data?.detail || e.message;
      setMessages(prev => [...prev, { 
          role: 'system', 
          content: `请求失败: ${errorMsg}`, 
          ts: new Date().toISOString() 
      }]);
    } finally {
      setLoading(false);
    }
  };

  const isWide = Dimensions.get('window').width >= 1100;

  // 宽屏时的侧边栏 Agent 列表
  const SidePanel = () => (
    <View style={styles.sidePanel}>
      <Text style={styles.sideTitle}>智能体</Text>
      <FlatList data={agents} keyExtractor={a=>a}
        renderItem={({item}) => {
          const active = selectedAgent === item;
          return (
            <Pressable style={[styles.agentItem, active && styles.agentItemActive]}>
              <Text style={[styles.agentItemText, active && styles.agentItemTextActive]}>{renderAgentIcon(item)} {item}</Text>
            </Pressable>
          );
        }}
      />
    </View>
  );

  // 窄屏时的顶部 Agent 列表
  const AgentRow = () => (
    <View style={styles.agentRow}> 
      <FlatList horizontal data={agents} keyExtractor={a=>a}
        contentContainerStyle={{paddingVertical: 6}}
        renderItem={({item}) => {
          const active = selectedAgent === item;
          return (
            <Pressable style={[styles.agentBtn, active && styles.agentBtnActive]}>
              <Text style={[styles.agentText, active && styles.agentTextActive]}>{renderAgentIcon(item)} {item}</Text>
            </Pressable>
          );
        }}
      />
    </View>
  );

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.topBar}> 
        <View style={styles.headerLeft}> 
          <Text style={styles.title}>大学生理财多智能体助手</Text>
        </View>
        <View style={styles.headerRight}>
          <Text style={styles.statusText}>{loading ? '模型处理中...' : '就绪'}</Text>
        </View>
      </View>
      <View style={[styles.main, isWide && styles.mainWide]}>
        {isWide && <SidePanel />}
        <View style={styles.chatWrapper}>
          {!isWide && <AgentRow />}
          <View style={styles.chatArea}>
            <FlatList
              ref={listRef}
              data={messages}
              onContentSizeChange={() => listRef.current?.scrollToEnd?.({animated:true})}
              keyExtractor={(_,i)=>String(i)}
              renderItem={({item}) => (
                <View style={[styles.msgRow, item.role === 'user' ? styles.rowRight : styles.rowLeft]}>
                  {item.role !== 'user' && <View style={[styles.avatar, styles.agentAvatar]}><Text style={styles.avatarText}>{agentEmoji(item.role)}</Text></View>}
                  <View style={[styles.msg, item.role === 'user' ? styles.userMsg : styles.agentMsg]}>
                    <View style={styles.msgHeader}>
                      <Text style={styles.msgRole}>{labelForRole(item.role)}</Text>
                      <Text style={styles.msgTs}>{formatTs(item.ts)}</Text>
                    </View>
                    <Markdown style={mdStyles}>{item.content}</Markdown>
                  </View>
                  {item.role === 'user' && <View style={[styles.avatar, styles.userAvatar]}><Text style={styles.avatarText}>🙋</Text></View>}
                </View>
              )}
              ListEmptyComponent={<View style={styles.empty}><Text style={styles.emptyText}>开始与助手对话吧！</Text></View>}
            />
            {loading && (
              <View style={[styles.msgRow, styles.rowLeft]}>
                <View style={[styles.avatar, styles.agentAvatar]}><Text style={styles.avatarText}>🤖</Text></View>
                <View style={[styles.msg, styles.agentMsg]}>
                  <Text style={styles.typing}>对方正在输入...</Text>
                </View>
              </View>
            )}
          </View>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              placeholder="输入你的问题、记录消费或查询...(Enter发送)"
              value={input}
              onChangeText={setInput}
              onSubmitEditing={() => send()}
              returnKeyType="send"
              blurOnSubmit={false}
            />
            <Pressable style={[styles.sendBtn, loading && {opacity:0.6}]} onPress={() => send()} disabled={loading}>
              <Text style={styles.sendText}>{loading ? '发送中...' : '发送'}</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </SafeAreaView>
  );
}
const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: theme.bg },
  topBar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 24, paddingTop: 16, paddingBottom: 14, backgroundColor: theme.headerBg, borderBottomWidth: 1, borderBottomColor: theme.border },
  headerLeft: { flexDirection: 'column' },
  headerRight: { paddingLeft: 16 },
  statusText: { fontSize: 12, color: theme.muted },
  title: { fontSize: 22, fontWeight: '700', color: theme.text },
  main: { flex: 1, flexDirection: 'column' },
  mainWide: { flexDirection: 'row' },
  sidePanel: { width: 200, backgroundColor: theme.sideBg, borderRightWidth: 1, borderRightColor: theme.border, paddingVertical: 12, paddingHorizontal: 12 },
  sideTitle: { fontSize: 13, fontWeight: '700', marginBottom: 8, color: theme.muted },
  agentItem: { paddingVertical: 8, paddingHorizontal: 10, borderRadius: 8, marginBottom: 6, backgroundColor: theme.chipBg },
  agentItemActive: { backgroundColor: theme.primary },
  agentItemText: { fontSize: 12, color: theme.text },
  agentItemTextActive: { color: '#fff', fontWeight: '700' },
  chatWrapper: { flex: 1, flexDirection: 'column' },
  agentRow: { flexDirection: 'row', paddingHorizontal: 12, borderBottomWidth: 1, borderBottomColor: theme.border, backgroundColor: theme.headerBg },
  agentBtn: { backgroundColor: theme.chipBg, paddingHorizontal: 12, paddingVertical: 8, borderRadius: 18, marginRight: 8 },
  agentBtnActive: { backgroundColor: theme.primary },
  agentText: { color: theme.text, fontSize: 12 },
  agentTextActive: { color: '#fff', fontWeight: '700' },
  chatArea: { flex: 1, padding: 12 },
  msgRow: { flexDirection: 'row', alignItems: 'flex-end', marginBottom: 12 },
  rowLeft: { justifyContent: 'flex-start' },
  rowRight: { justifyContent: 'flex-end' },
  avatar: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center', marginHorizontal: 6, backgroundColor: theme.avatarBg },
  userAvatar: { backgroundColor: theme.primaryMuted },
  agentAvatar: { backgroundColor: theme.chipBg },
  avatarText: { fontSize: 18 },
  msg: { padding: 12, borderRadius: 12, maxWidth: '80%' },
  userMsg: { backgroundColor: theme.userMsgBg, marginLeft: 'auto' },
  agentMsg: { backgroundColor: theme.agentMsgBg },
  msgHeader: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 6 },
  msgRole: { fontSize: 11, fontWeight: '700', color: theme.muted },
  msgTs: { fontSize: 10, color: theme.muted },
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingTop: 40 },
  emptyText: { color: theme.muted, fontSize: 16 },
  typing: { color: theme.muted, fontStyle: 'italic' },
  inputRow: { flexDirection: 'row', alignItems: 'center', padding: 12, borderTopWidth: 1, borderTopColor: theme.border, backgroundColor: theme.headerBg },
  input: { flex: 1, backgroundColor: theme.chipBg, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, color: theme.text, marginRight: 8 },
  sendBtn: { backgroundColor: theme.primary, paddingHorizontal: 18, paddingVertical: 10, borderRadius: 10 },
  sendText: { color: '#fff', fontWeight: '700' }
});
  
const mdStyles = {
    body: { color: theme.text, fontSize: 14, lineHeight: 20 },
    table: { borderWidth: 1, borderColor: theme.border, borderRadius: 8, overflow: 'hidden', marginTop: 6 },
    thead: { backgroundColor: theme.chipBg },
    th: { borderWidth: 1, borderColor: theme.border, padding: 8, color: theme.text },
    tr: { borderBottomWidth: 1, borderBottomColor: theme.border },
    td: { borderWidth: 1, borderColor: theme.border, padding: 8, color: theme.text },
    code_inline: { backgroundColor: theme.chipBg, color: theme.primary, paddingHorizontal: 6, paddingVertical: 2, borderRadius: 6, borderWidth: 1, borderColor: theme.border },
    blockquote: {
        backgroundColor: theme.chipBg,
        padding: 10,
        borderRadius: 8,
        borderLeftColor: theme.primary,
        borderLeftWidth: 4,
    },
};
  
function labelForRole(role){
    if(role === 'user') return '你';
    if(role === 'system') return '系统';
    return role;
}
  
function formatTs(ts){
    if(!ts) return '';
    try { return new Date(ts).toLocaleTimeString(); } catch { return ''; }
}
  
function renderAgentIcon(key){
    const map = { spending_advisor:'💡', consumption_analyst:'📊', record_confirm:'✅', friendly_student:'🤝', data_record:'📝', data_update:'🛠️', data_delete:'🗑️' };
    return map[key] || '🤖';
}
  
function agentEmoji(role){
    return renderAgentIcon(role) || '🤖';
}
