export interface components {
  schemas: {
    User: {
      id: number;
      email: string;
      first_name: string;
      last_name: string;
      role: "customer" | "vendor" | "admin";
      date_joined: string;
    };
    Vendor: {
      id: number;
      owner_id: number;
      owner_email: string;
      name: string;
      slug: string;
      description: string;
      verification_status: "pending" | "approved" | "rejected";
      rating: string;
      created_at: string;
      updated_at: string;
    };
    Category: {
      id: number;
      name: string;
      slug: string;
      parent: number | null;
      description: string;
      full_path: string;
    };
    CategoryTree: {
      id: number;
      name: string;
      slug: string;
      description: string;
      children: components["schemas"]["CategoryTree"][];
    };
    ProductAttributeValue: {
      id: number;
      attribute_id: number;
      attribute_name: string;
      value: string;
    };
    ProductAttribute: {
      id: number;
      name: string;
      slug: string;
      values: components["schemas"]["ProductAttributeValue"][];
    };
    SKU: {
      id: number;
      sku_code: string;
      price: string;
      stock: number;
      is_active: boolean;
      attributes: components["schemas"]["ProductAttributeValue"][];
      created_at: string;
      updated_at: string;
    };
    ProductVendorBrief: {
      id: number;
      name: string;
      slug: string;
      rating: string;
    };
    Product: {
      id: number;
      name: string;
      slug: string;
      description: string;
      image_url: string;
      is_active: boolean;
      category: components["schemas"]["Category"];
      vendor: components["schemas"]["ProductVendorBrief"];
      min_price: string | null;
      max_price: string | null;
      total_stock: number;
      avg_rating: number;
      reviews_count: number;
      skus: components["schemas"]["SKU"][];
      created_at: string;
      updated_at: string;
    };
    SemanticProduct: components["schemas"]["Product"] & {
      similarity: number | null;
    };
    SemanticSearchResponse: {
      query?: string;
      mode: "semantic" | "fts_fallback" | "category_fallback" | "popular_fallback";
      count: number;
      results: components["schemas"]["SemanticProduct"][];
    };
    Review: {
      id: number;
      product: number;
      user_id: number;
      user_email: string;
      user_name: string;
      rating: number;
      text: string;
      created_at: string;
      updated_at: string;
    };
    CartItem: {
      id: number;
      sku_id: number;
      sku_code: string;
      product_id: number;
      product_name: string;
      product_slug: string;
      vendor_name: string;
      unit_price: string;
      available_stock: number;
      attributes: components["schemas"]["ProductAttributeValue"][];
      quantity: number;
      subtotal: string;
    };
    Cart: {
      id: number | null;
      items: components["schemas"]["CartItem"][];
      total_items: number;
      total_amount: string;
    };
    ShippingAddress: {
      full_name: string;
      phone: string;
      city: string;
      street: string;
      postal_code?: string;
      comment?: string;
    };
    OrderItem: {
      id: number;
      sku_id: number;
      sku_code: string;
      vendor_id: number;
      vendor_name: string;
      product_name_snapshot: string;
      quantity: number;
      unit_price: string;
      line_total: string;
    };
    Order: {
      id: number;
      user_id: number;
      user_email: string;
      status: "pending" | "paid" | "shipped" | "completed" | "cancelled";
      total_amount: string;
      shipping_address: components["schemas"]["ShippingAddress"];
      items: components["schemas"]["OrderItem"][];
      created_at: string;
      updated_at: string;
    };
    Payment: {
      id: number;
      order: number;
      order_status: string;
      amount: string;
      status: "pending" | "succeeded" | "failed" | "refunded";
      provider: string;
      transaction_id: string;
      failure_reason: string;
      created_at: string;
    };
    Notification: {
      id: number;
      type:
        | "order_status"
        | "new_order"
        | "vendor_application"
        | "vendor_approved"
        | "vendor_rejected";
      payload: Record<string, unknown>;
      is_read: boolean;
      created_at: string;
    };
    VendorSummary: {
      vendor_id: number;
      vendor_name: string;
      total_revenue: string;
      total_orders: number;
      avg_order_value: string;
      conversion_rate: string;
      last_refreshed_at: string | null;
    };
    VendorSalesPoint: {
      period: string;
      orders_count: number;
      units_sold: number;
      revenue: string;
    };
    VendorSalesResponse: {
      granularity: "day" | "week" | "month";
      results: components["schemas"]["VendorSalesPoint"][];
    };
    VendorTopSKU: {
      rank: number;
      sku_id: number;
      sku_code: string;
      product_id: number;
      product_name: string;
      product_slug: string;
      current_price: string;
      current_stock: number;
      units_sold: number;
      revenue: string;
    };
    TimeseriesPoint: {
      date: string;
      value: string;
    };
    TimeseriesResponse: {
      metric: "revenue" | "units";
      period: string;
      from_date: string;
      to_date: string;
      points: components["schemas"]["TimeseriesPoint"][];
    };
    AnalyticsRefreshResponse: {
      status: string;
      task_id: string;
      detail: string;
    };
  };
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type User = components["schemas"]["User"];
export type Vendor = components["schemas"]["Vendor"];
export type Category = components["schemas"]["Category"];
export type CategoryTree = components["schemas"]["CategoryTree"];
export type ProductAttribute = components["schemas"]["ProductAttribute"];
export type SKU = components["schemas"]["SKU"];
export type Product = components["schemas"]["Product"];
export type SemanticProduct = components["schemas"]["SemanticProduct"];
export type SemanticSearchResponse = components["schemas"]["SemanticSearchResponse"];
export type Review = components["schemas"]["Review"];
export type Cart = components["schemas"]["Cart"];
export type ShippingAddress = components["schemas"]["ShippingAddress"];
export type Order = components["schemas"]["Order"];
export type Payment = components["schemas"]["Payment"];
export type NotificationItem = components["schemas"]["Notification"];
export type VendorSummary = components["schemas"]["VendorSummary"];
export type VendorSalesResponse = components["schemas"]["VendorSalesResponse"];
export type VendorTopSKU = components["schemas"]["VendorTopSKU"];
export type TimeseriesResponse = components["schemas"]["TimeseriesResponse"];
export type AnalyticsRefreshResponse = components["schemas"]["AnalyticsRefreshResponse"];