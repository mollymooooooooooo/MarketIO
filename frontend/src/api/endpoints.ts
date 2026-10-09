import { apiClient } from "./client";
import type {
  AnalyticsRefreshResponse,
  Cart,
  Category,
  CategoryTree,
  NotificationItem,
  Order,
  PaginatedResponse,
  Payment,
  Product,
  ProductAttribute,
  Review,
  SemanticSearchResponse,
  ShippingAddress,
  TimeseriesResponse,
  User,
  Vendor,
  VendorSalesResponse,
  VendorSummary,
  VendorTopSKU,
} from "./schema";

export const authApi = {
  register: async (payload: {
    email: string;
    password: string;
    password_confirm: string;
    first_name?: string;
    last_name?: string;
  }) => {
    const { data } = await apiClient.post<{ user: User; access: string; refresh: string }>(
      "/auth/register/",
      payload
    );
    return data;
  },
  login: async (payload: { email: string; password: string }) => {
    const { data } = await apiClient.post<{ user: User; access: string; refresh: string }>(
      "/auth/login/",
      payload
    );
    return data;
  },
  logout: async (refresh: string) => {
    await apiClient.post("/auth/logout/", { refresh });
  },
  me: async () => {
    const { data } = await apiClient.get<User>("/auth/me/");
    return data;
  },
};

export const vendorApi = {
  me: async () => {
    const { data } = await apiClient.get<Vendor>("/vendors/me/");
    return data;
  },
  create: async (payload: { name: string; description?: string }) => {
    const { data } = await apiClient.post<Vendor>("/vendors/", payload);
    return data;
  },
};

export const catalogApi = {
  getCategoriesTree: async () => {
    const { data } = await apiClient.get<CategoryTree[]>("/categories/?tree=true");
    return data;
  },
  getCategoriesFlat: async () => {
    const { data } = await apiClient.get<PaginatedResponse<Category>>("/categories/");
    return data.results;
  },
  getAttributes: async () => {
    const { data } = await apiClient.get<PaginatedResponse<ProductAttribute>>("/attributes/");
    return data.results;
  },
  getProducts: async (params: Record<string, string | number | boolean | undefined>) => {
    const { data } = await apiClient.get<PaginatedResponse<Product>>("/products/", { params });
    return data;
  },
  getProduct: async (slug: string) => {
    const { data } = await apiClient.get<Product>(`/products/${slug}/`);
    return data;
  },
  createProduct: async (payload: {
    name: string;
    description: string;
    category_id: number;
    is_active?: boolean;
    skus: {
      sku_code: string;
      price: string;
      stock: number;
      attribute_value_ids: number[];
    }[];
  }) => {
    const { data } = await apiClient.post<Product>("/products/", payload);
    return data;
  },
  semanticSearch: async (q: string) => {
    const { data } = await apiClient.get<SemanticSearchResponse>("/products/search/", {
      params: { q },
    });
    return data;
  },
  getSimilar: async (slug: string) => {
    const { data } = await apiClient.get<SemanticSearchResponse>(`/products/${slug}/similar/`);
    return data;
  },
  getRecommended: async () => {
    const { data } = await apiClient.get<SemanticSearchResponse>("/products/recommended/");
    return data;
  },
  getReviews: async (slug: string) => {
    const { data } = await apiClient.get<PaginatedResponse<Review>>(`/products/${slug}/reviews/`);
    return data;
  },
  createReview: async (slug: string, payload: { rating: number; text: string }) => {
    const { data } = await apiClient.post<Review>(`/products/${slug}/reviews/`, payload);
    return data;
  },
};

export const cartApi = {
  get: async () => {
    const { data } = await apiClient.get<Cart>("/cart/");
    return data;
  },
  addItem: async (payload: { sku_id: number; quantity: number }) => {
    const { data } = await apiClient.post<Cart>("/cart/items/", payload);
    return data;
  },
  updateItem: async (itemId: number, quantity: number) => {
    const { data } = await apiClient.patch<Cart>(`/cart/items/${itemId}/`, { quantity });
    return data;
  },
  removeItem: async (itemId: number) => {
    const { data } = await apiClient.delete<Cart>(`/cart/items/${itemId}/`);
    return data;
  },
};

export const orderApi = {
  list: async (scope?: "customer") => {
    const { data } = await apiClient.get<PaginatedResponse<Order>>("/orders/", {
      params: scope ? { scope } : undefined,
    });
    return data;
  },
  create: async (shipping_address: ShippingAddress) => {
    const { data } = await apiClient.post<Order>("/orders/", { shipping_address });
    return data;
  },
  updateStatus: async (orderId: number, status: Order["status"]) => {
    const { data } = await apiClient.patch<Order>(`/orders/${orderId}/status/`, { status });
    return data;
  },
  pay: async (orderId: number) => {
    const { data } = await apiClient.post<Payment>("/payments/", { order_id: orderId });
    return data;
  },
};

export const notificationsApi = {
  list: async () => {
    const { data } = await apiClient.get<PaginatedResponse<NotificationItem>>("/notifications/");
    return data;
  },
  unreadCount: async () => {
    const { data } = await apiClient.get<{ unread_count: number }>("/notifications/unread-count/");
    return data;
  },
  markRead: async (id: number) => {
    const { data } = await apiClient.post<NotificationItem>(`/notifications/${id}/read/`);
    return data;
  },
  markAllRead: async () => {
    const { data } = await apiClient.post<{ updated_count: number }>("/notifications/read-all/");
    return data;
  },
};

export const analyticsApi = {
  summary: async () => {
    const { data } = await apiClient.get<VendorSummary>("/vendor/analytics/summary/");
    return data;
  },
  sales: async (params: { from?: string; to?: string; granularity: "day" | "week" | "month" }) => {
    const { data } = await apiClient.get<VendorSalesResponse>("/vendor/analytics/sales/", {
      params,
    });
    return data;
  },
  topSkus: async (limit = 20) => {
    const { data } = await apiClient.get<VendorTopSKU[]>("/vendor/analytics/top-skus/", {
      params: { limit },
    });
    return data;
  },
  timeseries: async (metric: "revenue" | "units", period: string) => {
    const { data } = await apiClient.get<TimeseriesResponse>("/vendor/analytics/timeseries/", {
      params: { metric, period },
    });
    return data;
  },
  refresh: async () => {
    const { data } = await apiClient.post<AnalyticsRefreshResponse>("/vendor/analytics/refresh/");
    return data;
  },
};