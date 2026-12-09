const adapter = {
  name: 'standalone',
  supportsAuthenticatedActions: false,

  buildApiUrl(path, query = '') {
    return `${path}${query ? `?${query}` : ''}`;
  }
};

export default adapter;
