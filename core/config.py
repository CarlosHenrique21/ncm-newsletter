from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

# Carrega o .env para o AMBIENTE (os.environ), não só para o objeto settings.
# Necessário porque o LiteLLM (usado pelo ADK p/ openai/gpt-4o) lê a chave de
# OPENAI_API_KEY direto da variável de ambiente.
load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # LLM (mesma convenção da social-media-agency: roteamento via OpenAI/LiteLLM)
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    llm_model: str = Field("openai/gpt-4o", alias="LLM_MODEL")

    # Provedor de busca: "google" (Custom Search) ou "serper" (serper.dev)
    search_provider: str = Field("google", alias="SEARCH_PROVIDER")

    # Google Programmable Search / Custom Search JSON API
    # Crie a chave em https://developers.google.com/custom-search/v1/overview
    # e o mecanismo (cx) em https://programmablesearchengine.google.com/
    google_api_key: str = Field("", alias="GOOGLE_API_KEY")
    google_cse_id: str = Field("", alias="GOOGLE_CSE_ID")

    # Serper.dev — alternativa sem Google Cloud/billing (chave em https://serper.dev)
    serper_api_key: str = Field("", alias="SERPER_API_KEY")

    # Janela de busca (dateRestrict): d7 = últimos 7 dias, d1 = último dia
    search_date_restrict: str = Field("d7", alias="SEARCH_DATE_RESTRICT")
    max_results_per_query: int = Field(10, alias="MAX_RESULTS_PER_QUERY")

    # API
    api_host: str = Field("0.0.0.0", alias="API_HOST")
    api_port: int = Field(8010, alias="API_PORT")
    debug: bool = Field(False, alias="DEBUG")

    # Saída — newsletters diárias prontas para o site
    output_dir: str = Field("./output/newsletters", alias="OUTPUT_DIR")


settings = Settings()  # type: ignore[call-arg]
