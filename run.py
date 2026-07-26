"""
Smart Customer Support Agent — Startup Script.
Seeds the database, indexes the knowledge base, and starts the server.
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    print("\n🤖 Smart Customer Support Agent")
    print("=" * 50)

    # Step 1: Validate configuration
    print("\n📋 Step 1: Validating configuration...")
    from backend.config import Settings
    try:
        Settings.validate()
    except ValueError as e:
        print(f"\n{e}")
        sys.exit(1)

    # Step 2: Create database tables
    print("\n📋 Step 2: Setting up database...")
    from backend.database import create_tables
    # Import models to register them with Base
    import backend.models  # noqa: F401
    create_tables()

    # Step 3: Seed sample data
    print("\n📋 Step 3: Seeding sample data...")
    from backend.seed_data import seed_database
    seed_database()

    # Step 4: Index knowledge base
    print("\n📋 Step 4: Indexing knowledge base...")
    from backend.knowledge.indexer import index_knowledge_base
    index_knowledge_base()

    # Step 5: Start server
    print("\n" + "=" * 50)
    print("🚀 Starting server...")
    print(f"   📱 Chat UI:  http://localhost:{Settings.PORT}")
    print(f"   📊 Admin:    http://localhost:{Settings.PORT}/admin")
    print(f"   💚 Health:   http://localhost:{Settings.PORT}/api/health")
    print("=" * 50 + "\n")

    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=Settings.HOST,
        port=Settings.PORT,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
