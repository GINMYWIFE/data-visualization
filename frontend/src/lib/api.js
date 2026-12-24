import { onMounted, ref, shallowRef } from 'vue'

const cache = new Map()

/** 拼接前端静态数据地址（文件位于 public/data 下） */
export function dataUrl(name) {
  const base = import.meta.env.BASE_URL || '/'
  return `${base.replace(/\/?$/, '/')}data/${name.replace(/^\/+/, '')}`
}

/** 加载 JSON 并做内存缓存；失败时清理缓存以便重试 */
export function loadJson(name) {
  if (!cache.has(name)) {
    const request = fetch(dataUrl(name))
      .then((res) => {
        if (!res.ok) throw new Error(`加载 ${name} 失败（HTTP ${res.status}）`)
        return res.json()
      })
      .catch((err) => {
        cache.delete(name)
        throw err
      })
    cache.set(name, request)
  }
  return cache.get(name)
}

/** 组合式异步加载：页面挂载时执行 loader，返回响应式状态 */
export function useAsyncData(loader) {
  const data = shallowRef(null)
  const loading = ref(true)
  const error = ref(null)

  async function run() {
    loading.value = true
    error.value = null
    try {
      data.value = await loader()
    } catch (err) {
      error.value = err
    } finally {
      loading.value = false
    }
  }

  onMounted(run)
  return { data, loading, error, reload: run }
}
