const { API_BASE_URL } = require('../../utils/config');

Page({
  data: {
    loading: true,
    error: '',
    latest: null
  },

  onShow() {
    this.loadLatest();
  },

  loadLatest() {
    this.setData({ loading: true, error: '', latest: null });

    wx.login({
      success: ({ code }) => {
        if (!code) {
          this.setData({ loading: false, error: '登录失败' });
          return;
        }

        wx.request({
          url: `${API_BASE_URL}/api/session/login`,
          method: 'POST',
          header: {
            'content-type': 'application/json'
          },
          data: { code },
          success: (response) => {
            if (response.statusCode !== 200) {
              this.setData({ loading: false, error: '读取失败' });
              return;
            }
            this.setData({
              loading: false,
              latest: response.data.latest || null
            });
          },
          fail: () => {
            this.setData({ loading: false, error: '连接失败' });
          }
        });
      },
      fail: () => {
        this.setData({ loading: false, error: '登录失败' });
      }
    });
  },

  saveImage() {
    const latest = this.data.latest;
    if (!latest || !latest.url) {
      return;
    }

    wx.downloadFile({
      url: latest.url,
      success: (download) => {
        if (download.statusCode !== 200) {
          this.setData({ error: '下载失败' });
          return;
        }

        wx.saveImageToPhotosAlbum({
          filePath: download.tempFilePath,
          success: () => {
            wx.showToast({ title: '已保存', icon: 'success' });
          },
          fail: () => {
            this.setData({ error: '保存失败' });
          }
        });
      },
      fail: () => {
        this.setData({ error: '下载失败' });
      }
    });
  }
});
