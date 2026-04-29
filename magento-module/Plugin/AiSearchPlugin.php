<?php

declare(strict_types=1);

namespace AiSearch\SemanticSearch\Plugin;

use AiSearch\SemanticSearch\Helper\Config;
use GuzzleHttp\Client;
use GuzzleHttp\Exception\GuzzleException;
use Magento\Framework\Api\Search\DocumentFactory;
use Magento\Framework\Api\Search\SearchCriteriaInterface;
use Magento\Framework\Api\Search\SearchResultFactory;
use Magento\Search\Api\SearchInterface;
use Psr\Log\LoggerInterface;

class AiSearchPlugin
{
    private Config $config;
    private SearchResultFactory $searchResultFactory;
    private DocumentFactory $documentFactory;
    private LoggerInterface $logger;

    public function __construct(
        Config $config,
        SearchResultFactory $searchResultFactory,
        DocumentFactory $documentFactory,
        LoggerInterface $logger
    ) {
        $this->config = $config;
        $this->searchResultFactory = $searchResultFactory;
        $this->documentFactory = $documentFactory;
        $this->logger = $logger;
    }

    /**
     * Intercept search requests and delegate to AI semantic search service.
     *
     * Falls back to the original search engine if:
     * - The module is disabled
     * - The request is not a quick search (e.g. category filtering)
     * - No search term is found in the criteria
     * - The AI service is unreachable or returns an error
     *
     * @param SearchInterface $subject
     * @param callable $proceed
     * @param SearchCriteriaInterface $searchCriteria
     * @return \Magento\Framework\Api\Search\SearchResultInterface
     */
    public function aroundSearch(
        SearchInterface $subject,
        callable $proceed,
        SearchCriteriaInterface $searchCriteria
    ) {
        // Only intercept quick_search_container requests
        if (!$this->config->isEnabled()) {
            return $proceed($searchCriteria);
        }

        if ($searchCriteria->getRequestName() !== 'quick_search_container') {
            return $proceed($searchCriteria);
        }

        // Extract the search term from filter groups
        $queryText = $this->extractSearchTerm($searchCriteria);
        if (empty($queryText)) {
            return $proceed($searchCriteria);
        }

        try {
            $productIds = $this->callAiService($queryText);
        } catch (\Exception $e) {
            $this->logger->warning(
                'AiSearch: AI service call failed, falling back to default search.',
                ['exception' => $e->getMessage(), 'query' => $queryText]
            );
            return $proceed($searchCriteria);
        }

        if (empty($productIds)) {
            return $proceed($searchCriteria);
        }

        return $this->buildSearchResult($searchCriteria, $productIds);
    }

    /**
     * Extract search term value from the SearchCriteria filter groups.
     */
    private function extractSearchTerm(SearchCriteriaInterface $searchCriteria): string
    {
        foreach ($searchCriteria->getFilterGroups() as $filterGroup) {
            foreach ($filterGroup->getFilters() as $filter) {
                if ($filter->getField() === 'search_term') {
                    return trim((string) $filter->getValue());
                }
            }
        }
        return '';
    }

    /**
     * Call the AI semantic search FastAPI service.
     *
     * @return int[] Product IDs ranked by relevance.
     * @throws GuzzleException|\RuntimeException
     */
    private function callAiService(string $query): array
    {
        $apiUrl = rtrim($this->config->getApiUrl(), '/') . '/search';
        $topK   = $this->config->getTopK();
        $timeout = $this->config->getTimeout();

        $client = new Client(['timeout' => $timeout]);

        $response = $client->post($apiUrl, [
            'json' => [
                'query' => $query,
                'top_k' => $topK,
            ],
        ]);

        $body = json_decode((string) $response->getBody(), true);

        if (!isset($body['results']) || !is_array($body['results'])) {
            throw new \RuntimeException('Invalid response from AI service: missing "results" key.');
        }

        $this->logger->info(
            'AiSearch: AI service returned results.',
            ['query' => $query, 'count' => count($body['results'])]
        );

        return array_map('intval', $body['results']);
    }

    /**
     * Build a SearchResultInterface populated with Document items for the given product IDs.
     */
    private function buildSearchResult(
        SearchCriteriaInterface $searchCriteria,
        array $productIds
    ): \Magento\Framework\Api\Search\SearchResultInterface {
        $items = [];
        foreach ($productIds as $productId) {
            /** @var \Magento\Framework\Api\Search\Document $document */
            $document = $this->documentFactory->create();
            $document->setId($productId);
            $items[] = $document;
        }

        /** @var \Magento\Framework\Api\Search\SearchResult $searchResult */
        $searchResult = $this->searchResultFactory->create();
        $searchResult->setSearchCriteria($searchCriteria);
        $searchResult->setItems($items);
        $searchResult->setTotalCount(count($items));

        return $searchResult;
    }
}
