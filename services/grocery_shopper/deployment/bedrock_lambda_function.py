import json
import logging
import datetime
import random

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Example categories data
EXAMPLE_CATEGORIES = [
    {"id": 12, "name": "Aceite, especias y salsas", "order": 7, "is_extended": False, "categories": [
        {"id": 112, "name": "Aceite, vinagre y sal"}, {"id": 115, "name": "Especias"},
        {"id": 116, "name": "Mayonesa, ketchup y mostaza"}, {"id": 117, "name": "Otras salsas"}
    ]},
    {"id": 18, "name": "Agua y refrescos", "order": 8, "is_extended": False, "categories": [
        {"id": 156, "name": "Agua"}, {"id": 163, "name": "Isotónico y energético"},
        {"id": 158, "name": "Refresco de cola"}, {"id": 159, "name": "Refresco de naranja y de limón"}
    ]},
    {"id": 15, "name": "Aperitivos", "order": 9, "is_extended": False, "categories": [
        {"id": 135, "name": "Aceitunas y encurtidos"}, {"id": 133, "name": "Frutos secos y fruta desecada"},
        {"id": 132, "name": "Patatas fritas y snacks"}
    ]},
    {"id": 3, "name": "Carne", "order": 17, "is_extended": False, "categories": [
        {"id": 38, "name": "Aves y pollo"}, {"id": 37, "name": "Cerdo"},
        {"id": 40, "name": "Vacuno"}, {"id": 44, "name": "Hamburguesas y picadas"}
    ]},
    {"id": 2, "name": "Marisco y pescado", "order": 442, "is_extended": False, "categories": [
        {"id": 32, "name": "Marisco"}, {"id": 34, "name": "Pescado congelado"},
        {"id": 31, "name": "Pescado fresco"}, {"id": 36, "name": "Salazones y ahumados"}
    ]}
]

def get_example_products(keywords: list) -> list:
    """Generate example products based on keywords."""
    products = []
    base_date = datetime.date.today()

    # Chicken products
    if any(k in ['pollo', 'aves', 'carne', 'protein', 'proteína'] for k in keywords):
        products.extend([
            {
                'id': "P001", 'name': "Pechuga de Pollo Fresca", 'slug': "pechuga-pollo-fresca",
                'subcategory': "Aves y pollo",
                'price': {'unit_price': "4.50", 'reference_price': "9.00", 'reference_format': "kg"},
                'packaging': "Bandeja 500g", 'thumbnail': "url_pollo.jpg",
                'expiration_date': (base_date + datetime.timedelta(days=random.randint(3, 7))).isoformat()
            },
            {
                'id': "P003", 'name': "Muslos de Pollo Mercadona", 'slug': "muslos-pollo-mercadona",
                'subcategory': "Aves y pollo",
                'price': {'unit_price': "2.85", 'reference_price': "5.70", 'reference_format': "kg"},
                'packaging': "Bandeja 500g", 'thumbnail': "url_muslos.jpg",
                'expiration_date': (base_date + datetime.timedelta(days=random.randint(2, 5))).isoformat()
            }
        ])

    # Fish/tuna products
    if any(k in ['atun', 'pescado', 'conservas', 'protein', 'proteína'] for k in keywords):
        products.append({
            'id': "P002", 'name': "Atún Claro en Aceite de Girasol Hacendado", 'slug': "atun-aceite-hacendado",
            'subcategory': "Atún y otras conservas de pescado",
            'price': {'unit_price': "3.10", 'reference_price': "10.33", 'reference_format': "kg escurrido"},
            'packaging': "Pack 3 latas", 'thumbnail': "url_atun.jpg",
            'expiration_date': (base_date + datetime.timedelta(days=random.randint(180, 730))).isoformat()
        })

    # Oil products
    if any(k in ['aceite', 'oliva', 'cooking'] for k in keywords):
        products.append({
            'id': "4740", 'name': "Aceite de oliva virgen extra Hacendado", 'slug': "aceite-oliva-virgen-extra-hacendado-botella",
            'subcategory': "Aceite, vinagre y sal",
            'price': {'unit_price': "4.65", 'reference_price': "4.650", 'reference_format': "L"},
            'packaging': "Botella 1L", 'thumbnail': "https://prod-mercadona.imgix.net/images/bd24852bbc69423ae3bfed7fa04d4f28.jpg?fit=crop&h=300&w=300",
            'expiration_date': (base_date + datetime.timedelta(days=random.randint(365, 730))).isoformat()
        })

    # Dairy products
    if any(k in ['yogur', 'postres', 'lacteos', 'dairy', 'leche'] for k in keywords):
        products.extend([
            {
                'id': "Y001", 'name': "Yogur Natural Hacendado", 'slug': "yogur-natural-hacendado",
                'subcategory': "Yogures naturales y sabores",
                'price': {'unit_price': "1.10", 'reference_price': "1.10", 'reference_format': "pack"},
                'packaging': "Pack 8 unidades", 'thumbnail': "url_yogur.jpg",
                'expiration_date': (base_date + datetime.timedelta(days=random.randint(10, 25))).isoformat()
            },
            {
                'id': "L001", 'name': "Leche Entera Hacendado", 'slug': "leche-entera-hacendado",
                'subcategory': "Leche",
                'price': {'unit_price': "0.82", 'reference_price': "0.82", 'reference_format': "L"},
                'packaging': "Brick 1L", 'thumbnail': "url_leche.jpg",
                'expiration_date': (base_date + datetime.timedelta(days=random.randint(5, 10))).isoformat()
            }
        ])

    # Bread and cereals
    if any(k in ['pan', 'cereales', 'desayuno', 'bread', 'cereal'] for k in keywords):
        products.append({
            'id': "B001", 'name': "Pan de Molde Integral Hacendado", 'slug': "pan-molde-integral",
            'subcategory': "Pan de molde y tostado",
            'price': {'unit_price': "0.95", 'reference_price': "1.90", 'reference_format': "kg"},
            'packaging': "Bolsa 500g", 'thumbnail': "url_pan.jpg",
            'expiration_date': (base_date + datetime.timedelta(days=random.randint(3, 8))).isoformat()
        })

    return products

def lambda_handler(event, context):
    """
    Bedrock Agent Lambda function handler
    Handles product search requests from Bedrock agents
    """
    logger.info(f"Received event from Bedrock Agent: {json.dumps(event)}")
    
    try:
        # Parse Bedrock Agent event structure
        action_group = event.get('actionGroup', '')
        api_path = event.get('apiPath', '')
        http_method = event.get('httpMethod', 'POST')
        request_body = event.get('requestBody', {})
        
        # Extract parameters from request body
        parameters = {}
        if 'content' in request_body and 'application/json' in request_body['content']:
            properties = request_body['content']['application/json'].get('properties', [])
            for prop in properties:
                parameters[prop['name']] = prop['value']
        
        logger.info(f"Extracted parameters: {parameters}")
        logger.info(f"API Path: {api_path}")
        
        # Route based on API path
        if api_path == '/search_products':
            return handle_search_products(parameters)
        elif api_path == '/list_categories':
            return handle_list_categories(parameters)
        elif api_path == '/get_products':
            return handle_get_products(parameters)
        else:
            return {
                'messageVersion': '1.0',
                'response': {
                    'actionGroup': action_group,
                    'apiPath': api_path,
                    'httpMethod': http_method,
                    'httpStatusCode': 400,
                    'responseBody': {
                        'application/json': {
                            'body': json.dumps({
                                'error': f'Unknown API path: {api_path}',
                                'available_paths': ['/search_products', '/list_categories', '/get_products']
                            })
                        }
                    }
                }
            }
            
    except Exception as e:
        logger.error(f"Error processing request: {str(e)}", exc_info=True)
        return {
            'messageVersion': '1.0',
            'response': {
                'actionGroup': event.get('actionGroup', ''),
                'apiPath': event.get('apiPath', ''),
                'httpMethod': event.get('httpMethod', 'POST'),
                'httpStatusCode': 500,
                'responseBody': {
                    'application/json': {
                        'body': json.dumps({
                            'error': f'Internal server error: {str(e)}'
                        })
                    }
                }
            }
        }

def handle_search_products(parameters):
    """Handle product search requests"""
    keywords_str = parameters.get('keywords', '')
    max_results = int(parameters.get('max_results', 10))
    
    if not keywords_str:
        return create_error_response('Keywords parameter is required', 400)
    
    keywords = [kw.strip().lower() for kw in keywords_str.split(',') if kw.strip()]
    logger.info(f"Searching for products with keywords: {keywords}")
    
    matching_products = get_example_products(keywords)
    matching_products = matching_products[:max_results]
    
    response_data = {
        'keywords': keywords,
        'products': matching_products,
        'total_products': len(matching_products),
        'search_date': datetime.datetime.now().isoformat()
    }
    
    return create_success_response(response_data)

def handle_list_categories(parameters):
    """Handle category listing requests"""
    logger.info("Listing product categories")
    
    response_data = {
        'categories': EXAMPLE_CATEGORIES,
        'total_categories': len(EXAMPLE_CATEGORIES)
    }
    
    return create_success_response(response_data)

def handle_get_products(parameters):
    """Handle get products by category requests"""
    category_id = parameters.get('category_id', '')
    max_results = int(parameters.get('max_results', 10))
    
    if not category_id:
        return create_error_response('Category ID parameter is required', 400)
    
    logger.info(f"Getting products for category: {category_id}")
    
    # Find category info
    category_info = next((cat for cat in EXAMPLE_CATEGORIES if str(cat.get('id')) == category_id), None)
    if not category_info:
        category_info = {'id': category_id, 'name': f"Category {category_id}"}
    
    # Return example products for any category
    example_products = get_example_products(['pollo', 'atun', 'aceite', 'yogur'])[:max_results]
    
    response_data = {
        'category': {'id': category_info.get('id'), 'name': category_info.get('name')},
        'products': example_products,
        'total_products': len(example_products)
    }
    
    return create_success_response(response_data)

def create_success_response(data):
    """Create a successful Bedrock Agent response"""
    response = {
        'messageVersion': '1.0',
        'response': {
            'actionGroup': 'mercadona_product_search',
            'apiPath': '/search_products',  # This could be dynamic
            'httpMethod': 'POST',
            'httpStatusCode': 200,
            'responseBody': {
                'application/json': {
                    'body': json.dumps(data, ensure_ascii=False)
                }
            }
        }
    }
    logger.info(f"Returning response to Bedrock Agent: {json.dumps(response)}")
    return response

def create_error_response(error_message, status_code):
    """Create an error Bedrock Agent response"""
    response = {
        'messageVersion': '1.0',
        'response': {
            'actionGroup': 'mercadona_product_search',
            'apiPath': '/error',
            'httpMethod': 'POST',
            'httpStatusCode': status_code,
            'responseBody': {
                'application/json': {
                    'body': json.dumps({
                        'error': error_message
                    })
                }
            }
        }
    }
    logger.error(f"Returning error response to Bedrock Agent: {json.dumps(response)}")
    return response