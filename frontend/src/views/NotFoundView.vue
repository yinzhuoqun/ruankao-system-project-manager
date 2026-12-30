<template>
  <div class="not-found-page">
    <div class="not-found-code">404</div>
    <h1>页面不存在</h1>
    <p>你访问的地址可能已失效或输入有误，回到知识地图继续学习吧。</p>
    <div class="not-found-actions">
      <router-link to="/" class="continue-btn">返回知识地图</router-link>
      <router-link to="/highlights" class="not-found-secondary">去速记卡片</router-link>
    </div>
  </div>
</template>
