import { createApp } from 'vue'
import App from './App.vue'
import './styles/main.css'
// 注册 ECharts 词云系列（内部复用同一份 echarts 实例）
import 'echarts-wordcloud'

createApp(App).mount('#app')
