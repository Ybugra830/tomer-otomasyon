/**
 * DRF PageNumberPagination ({ count, next, previous, results }) ve
 * geriye dönük düz dizi yanıtlarını güvenli biçimde normalize eder.
 */
export const extractPaginatedData = (data) => {
  if (Array.isArray(data)) {
    return {
      items: data,
      count: data.length,
      next: null,
      previous: null,
    };
  }

  if (data && Array.isArray(data.results)) {
    return {
      items: data.results,
      count: typeof data.count === 'number' ? data.count : data.results.length,
      next: data.next || null,
      previous: data.previous || null,
    };
  }

  return {
    items: [],
    count: 0,
    next: null,
    previous: null,
  };
};
