let APIS = {
    API_ADMIN: "/api/admin",
    API_BOOKS: "/api/books",
    API_CHAT: "/api/chat",
    API_SEARCH: "/api/search",
    API_HISTORY: "/api/history",
    API_ORDERS: "/api/orders",
    API_PRINT: "/api/print",
    API_ADMIN_PRINT: "/api/admin/print",
    API_ADMIN_ORDERS: "/api/admin/orders",
    API_PRINT_CONFIG: "/api/print/config",
    API_FEEDBACK: "/api/feedback"
};

let testing = false

if (testing) {
    APIS = {
        API_ADMIN: "http://localhost:8000/api/admin",
        API_BOOKS: "http://localhost:8000/api/books",
        API_CHAT: "http://localhost:8000/api/chat",
        API_SEARCH: "http://localhost:8000/api/search",
        API_ORDERS: "http://localhost:8000/api/orders",
        API_HISTORY: "http://localhost:8000/api/history",
        API_PRINT: "http://localhost:8000/api/print",
        API_ADMIN_PRINT: "http://localhost:8000/api/admin/print"
    }
}

APIS.API_PRINT_UPLOAD = location.hostname === "libraryintelligente.vercel.app"
    ? "https://library-intelligente.fastapicloud.dev/api/print" : APIS.API_PRINT;
