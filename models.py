import typing
import pandas
import matplotlib.pyplot as plt

import database
import assets

class PortfolioTracker:
    def __init__(self, excel_path: str) -> None:
        self._excel_path = excel_path
        self._transactions_data: typing.Optional[pandas.DataFrame] = None
        self._accounts_data: typing.Optional[pandas.DataFrame] = None
        self._assets_data: typing.Optional[pandas.DataFrame] = None

        self.holdings: pandas.DataFrame = pandas.DataFrame(columns=['class', 'quantity', 'average unit cost', 'cost', 'value'])
        self.savings: pandas.DataFrame = pandas.DataFrame(columns=['rate', 'cost', 'value'])
        self.realized: pandas.DataFrame = pandas.DataFrame(columns=['date', 'account', 'symbol', 'quantity', 'proceeds', 'cost', 'gain'])
        self.flows: pandas.DataFrame = pandas.DataFrame(columns=['date', 'account', 'amount'])
        self.cash: set[typing.Optional[float]] = set()
        self._issues: list[typing.Optional[float]] = []

    def load_data(self) -> None:
        data: database.Database = database.Database(self._excel_path)
        data.load_data()

        self._transactions_data = data.transactions_data
        self._accounts_data = data.accounts_data
        self._assets_data = data.assets_data

    def get_holdings(self) -> None:
        '''
        Calculates and updates the holdings portfolio DataFrame ("self.holdings").

        This methods processes all market assets and transactions loaded in the tracker to compute:
            - Current active quantity held per asset symbol.
            - Total out-of-pocket acquisition cost (cost basis).
            - Weighted average unit cost

        The transaction types handled are those authorized for market assets in our excel model:
            - BUY : Increases quantity and adds to the total cost basis
            - SELL : Decreases quantity and proportionally reduces cost using the current average unit cost (cf. the "Mathematical Formulas" section)
            - SPLIT : Increases quantity without altering the total cost basis, the exact quantity added being already calculated in the excel file
            - TRANSFER_IN / TRANSFER_OUT : Adjusts fees and account quantites/costs
        
        Mathematical Formulas :
            1. Cost basis update on BUY (C_t):
                    C_t = C_{t-1} + (q_t * p_t) + f_t
               where q_t: quantity purchased, p_t: unit price, f_t: fees
        
            2. Cost basis udapte on SELL (C_t):
                    C_t = C_{t-1} - (q_t * auc_{t-1} + f_t
               where q_t: quantity sold, p_t: unit price, auc_{t-1}: average cost per unit before the sale, f_t: fees

            3. Average unit cost (auc_t):
                    auc_t = C_t / Q_t
               where C_t: total cost, Q_t: total remaining quantity
            
        Return:
            None. Updates "self.holdings" in place.
        '''

        # Initializing holdings rows from assets data
        try:
            assert self._assets_data is not None
            for _, asset in self._assets_data.iterrows():
                new_asset_row: pandas.DataFrame = pandas.DataFrame([[asset['asset_class'], 0, None, 0, 0]], columns=['class', 'quantity', 'average unit cost', 'cost', 'value'], index=[asset['symbol']])
                self.holdings = pandas.concat([self.holdings, new_asset_row])
        
        except AssertionError:
            print('Error: Assets data is not loaded. Please load the data first using the "load_data" method.')
            return
        
        # Iterating through transactions to update the quantity and cost columns of the portfolio
        try:
            assert self._transactions_data is not None
            for _, transaction in self._transactions_data.iterrows():

                # Discriminazing between market assets contained in holdings and cash & liquid savings (with no symbols in self._transactions_data)
                if not pandas.isnull(transaction['symbol']):

                    tx_symbol: str = transaction['symbol']
                    tx_type: str = transaction['type']

                    # Converting missing values to 0
                    tx_quantity: float = transaction['quantity'] if not pandas.isnull(transaction['quantity']) else 0
                    tx_price: float = transaction['price'] if not pandas.isnull(transaction['price']) else 0
                    tx_fees: float = transaction['fees'] if not pandas.isnull(transaction['fees']) else 0

                    # Managing different types of transactions allowed for market assets (BUY, SELL, TRANSFER_IN, TRANSFER_OUT, SPLIT). DIVIDEND is excluded as it does not impact the holdings
                    if tx_type == 'BUY':
                        self.holdings.loc[tx_symbol, ['cost']] += (tx_quantity * tx_price) + tx_fees
                        self.holdings.loc[tx_symbol, ['quantity']] += tx_quantity

                    elif tx_type == 'SELL':
                        current_quantity: float = typing.cast(float, self.holdings.at[tx_symbol, 'quantity'])
                        current_cost: float = typing.cast(float, self.holdings.at[tx_symbol, 'cost'])

                        if current_quantity > 0:
                            current_average_unit_cost: float = current_cost / current_quantity
                            self.holdings.loc[tx_symbol, ['cost']] -= tx_quantity * current_average_unit_cost

                        self.holdings.loc[tx_symbol, ['cost']] += tx_fees
                        self.holdings.loc[tx_symbol, ['quantity']] -= tx_quantity 
                    
                    elif tx_type == 'TRANSFER_IN':
                        self.holdings.loc[tx_symbol, ['cost']] += tx_fees

                    elif tx_type == 'TRANSFER_OUT':
                        self.holdings.loc[tx_symbol, ['cost']] -= tx_fees

                    elif tx_type == 'SPLIT':
                        self.holdings.loc[tx_symbol, ['quantity']] += tx_quantity

            # Iterating through assets in the portfolio to calculate the average unit cost and the value at the previous close
            for symbol, holding in self.holdings.iterrows():

                # Calculating the average unit cost
                if holding['quantity'] > 0:
                    self.holdings.loc[symbol, ['average unit cost']] = holding['cost'] / holding['quantity']
                else:
                    self.holdings.loc[symbol, ['average unit cost']] = 0

                # Calculating value at the previous cost
                self.holdings.loc[symbol, ['value']] = holding['quantity'] * assets.Asset(str(symbol)).get_price()
    
        except AssertionError:
            print('Error: Transactions data is not loaded. Please load the data first using the "load_data" method.')
            return

    def get_savings(self) -> None:
        '''
        Saving accounts : PEL, LIVRET_A, LIVRET_JEUNE
        '''

        # Initializing savings rows from accounts data
        try:
            assert self._accounts_data is not None
            for _, account in self._accounts_data.iterrows():
                if account['type'] == 'SAVINGS':
                    new_saving_row: pandas.DataFrame = pandas.DataFrame([[account['rate'], 0, 0]], columns=['rate', 'cost', 'value'], index=[account['account']])
                    self.savings = pandas.concat([self.savings, new_saving_row])

        except AssertionError:
            print('Error: Accounts data is not loaded. Please load the data first using the "load_data" method.')
            return

        # Iterating through transactions to update the quantity and cost columns of the portfolio
        try:
            assert self._transactions_data is not None
            for _, transaction in self._transactions_data.iterrows():
                tx_account: str = transaction['account']

                # Discriminazing between cash & liquid savings contained in savings and market assets (with no symbols in self._transactions_data)
                if tx_account in self.savings.index:

                    tx_type: str = transaction['type']
                    tx_amount: float = transaction['amount']

                    # Managing different types of transactions allowed for savings (DEPOSIT, WITHDRAW, INTEREST)
                    if tx_type == 'DEPOSIT':
                        self.savings.loc[tx_account, ['value']] += tx_amount
                        self.savings.loc[tx_account, ['cost']] += tx_amount

                    if tx_type == 'WITHDRAW':
                        self.savings.loc[tx_account, ['value']] -= tx_amount
                        self.savings.loc[tx_account, ['cost']] -= tx_amount

                    if tx_type == 'INTEREST':
                        self.savings.loc[tx_account, ['value']] += tx_amount
        
        except AssertionError:
            print('Error: Transactions data is not loaded. Please load the data first using the "load_data" method.')
            return

    def get_total_savings(self) -> float:
        return sum(self.savings['value'])

    def plot_holdings_weights(self) -> None:
            '''
            
            '''
    
            cleaned_holdings: pandas.DataFrame = pandas.DataFrame(self.holdings['value'], index=self.holdings.index)
    
            plt.figure()
            plt.pie(list(cleaned_holdings['value']), labels=list(cleaned_holdings.index))

    def plot_savings_weights(self) -> None:
            '''
            
            '''
    
            cleaned_savings: pandas.DataFrame = pandas.DataFrame(self.savings['value'], index=self.savings.index)
    
            plt.figure()
            plt.pie(list(cleaned_savings['value']), labels=list(cleaned_savings.index))

    def plot_portfolio_weights_by_class(self) -> None:
        portfolio_values_by_class: pandas.DataFrame = pandas.DataFrame([[self.get_total_savings()]], columns=['value'], index=['SAVINGS'])

        for _, asset in self.holdings.iterrows():
            if not asset['class'] in portfolio_values_by_class.index:
                new_class_row: pandas.DataFrame = pandas.DataFrame([[asset['value']]], columns=['value'], index=[asset['class']])
                portfolio_values_by_class = pandas.concat([portfolio_values_by_class, new_class_row])
            else:
                portfolio_values_by_class.loc[asset['class'], ['value']] += asset['value']

        plt.figure()
        plt.pie(list(portfolio_values_by_class['value']), labels=list(portfolio_values_by_class.index))

    def visualize_plots(self) -> None:
        plt.show()

if __name__ == '__main__':
    portfolio = PortfolioTracker('transaction_journal_example.xlsx')

    portfolio.load_data()
    portfolio.get_holdings()
    portfolio.get_savings()
    portfolio.plot_savings_weights()
    portfolio.plot_holdings_weights()
    portfolio.plot_portfolio_weights_by_class()

    portfolio.visualize_plots()