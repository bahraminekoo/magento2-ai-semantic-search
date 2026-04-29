<?php

declare(strict_types=1);

namespace AiSearch\SemanticSearch\Helper;

use Magento\Framework\App\Helper\AbstractHelper;
use Magento\Store\Model\ScopeInterface;

class Config extends AbstractHelper
{
    private const XML_PATH_ENABLED  = 'catalog/ai_semantic_search/enabled';
    private const XML_PATH_API_URL  = 'catalog/ai_semantic_search/api_url';
    private const XML_PATH_TOP_K    = 'catalog/ai_semantic_search/top_k';
    private const XML_PATH_TIMEOUT  = 'catalog/ai_semantic_search/timeout';

    /**
     * Check if AI semantic search is enabled.
     */
    public function isEnabled(): bool
    {
        return (bool) $this->scopeConfig->getValue(
            self::XML_PATH_ENABLED,
            ScopeInterface::SCOPE_STORE
        );
    }

    /**
     * Get the AI service base URL.
     */
    public function getApiUrl(): string
    {
        return (string) $this->scopeConfig->getValue(
            self::XML_PATH_API_URL,
            ScopeInterface::SCOPE_STORE
        );
    }

    /**
     * Get the top-K results count.
     */
    public function getTopK(): int
    {
        return (int) $this->scopeConfig->getValue(
            self::XML_PATH_TOP_K,
            ScopeInterface::SCOPE_STORE
        );
    }

    /**
     * Get the HTTP request timeout in seconds.
     */
    public function getTimeout(): int
    {
        return (int) $this->scopeConfig->getValue(
            self::XML_PATH_TIMEOUT,
            ScopeInterface::SCOPE_STORE
        );
    }
}
