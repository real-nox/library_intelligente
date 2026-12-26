let APIS = {
    API_ADMIN: API_BASE + "/api/admin",
    API_BOOKS: API_BASE + "/api/books",
    API_CHAT: API_BASE + "/api/chat",
    API_SEARCH: API_BASE + "/api/search",
    API_HISTORY: API_BASE + "/api/history",
    API_ORDERS: API_BASE + "/api/orders",
    API_PRINT: "/api/print",
    API_ADMIN_PRINT: "/api/admin/print",
};

let testing = false

if (testing) {
    APIS = {
        API_ADMIN: "http://localhost:8000/admin",
        API_BOOKS: "http://localhost:8000/books",
        API_CHAT: "http://localhost:8000/chat",
        API_SEARCH: "http://localhost:8000/search",
        API_HISTORY: "http://localhost:8000/history",
        API_PRINT: "http://localhost:8000/print",
        API_ADMIN_PRINT: "http://localhost:8000/admin/print"
    }
}