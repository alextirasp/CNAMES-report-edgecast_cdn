'''
Generate csv report of all cnames and corresponding origin URLs for all MCCs in the target PCC

alexander.tiraspolsky@verizondigitalmedia.com
Python 3
v1

Invocation:
python3 PCC_CNAMEs_report.py -p <PCC_HexID> -c <configuration.txt>

- <PCC_HexID> Valid HexId of the target PCC to be reported
- <configuration txt> text file with the following configuration lines:
	[portal settings]
	auth_token = <authorization token string>

'''



import sys
import os
import string
import csv
from datetime import datetime as dt
from argparse import ArgumentParser
from configparser import ConfigParser

missing_modules = []
try:
	import ujson as json
except ImportError:
	missing_modules.append('ujson')
try:
	import requests
	requests.packages.urllib3.disable_warnings()
except ImportError:
	missing_modules.append('requests')
try:
	import tqdm
except ImportError:
	missing_modules.append('tqdm')



if missing_modules != []:
	print('ERROR: You must have the following modules installed:')
	for module in missing_modules:
		print('\t',module)
	print("Try the following command: pip install", end=' ')
	for module in missing_modules:
		print(module, end=' ')
		print('\n')
	sys.exit()

config_file_sections = ['portal settings']	#sections allowed in <configuration txt> file

# The "headers" dict contains information that needs to be sent with every API request.
# The "authorization" and "host" fields are populated in "initialize_headers()".

headers = {
	'Accept'		:	'application/json',
	'Content-Type' 	: 	'application/json',
	'authorization' :	'',
	'host'			:	'api.edgecast.com'
}

CSV_headers = ['AN' ,'Account name','Platform' ,'CNAME' ,'Origin http', 'Origin https' ]

portal = {}			# populated from configuration file "portal settings" section


description = 'This script creates csv file with all CNAMES and Origins for every AN from the file (-a). Uses token from the file (-c)'
epilog = 'This script has minimal error checking. If you run into issues, the most likely reason is a misconfigured configuration file.'

def parse_inputs():
	parser = ArgumentParser(description = description, epilog = epilog)
	parser.add_argument('-p', '--PCC_HexID', help = 'specify PCC HexID for Cnames and Origins report', type = str, dest = 'PCC_HexID')
	parser.add_argument('-c', '--config', help = 'specify a configuration file', type = str, dest = 'config')
	global args
	args = parser.parse_args()

	if not args.config:
		sys.exit('ERROR: You need to specifiy configuration file with "-c"')
	if not args.PCC_HexID:
		sys.exit('ERROR: You need to specify PCC HexID with "-p"')

def get_config():
	global template_profile
	if os.path.exists(args.config):
		config = ConfigParser()
		config.optionxform = str	# maintain uppercase and lowercase in config file
		config.read(args.config)


		#[portal settings] section
		if config.options('portal settings') == ['auth_token']:
			portal['auth_token'] = config.get('portal settings', 'auth_token')
		else:
			sys.exit('ERROR: Configuration file [portal settings] should contain auth_token value')


		# apply configuration to request headers
		headers['authorization'] = 'TOK:' + portal['auth_token']


	else:
		sys.exit('ERROR: Configuration file does not exist: %s' % args.config)



def origins_list(AN, platform):
#returns list of origin records, each record is a tuple ("directory string", list of http URLs, list of https URLs, True)
	origins=[]

	url = 'https://api.edgecast.com/v2/mcc/customers/'+AN+'/origins/'+platform

	req = requests.get(url, headers = headers)

	#print 'Dumping AN ',AN,'\n'

	if req.status_code != 200:
		return( origins )

	origins_json = json.loads(req.text)

	for origin_json in origins_json:
		directory = origin_json["DirectoryName"]
		origin_http = []
		origin_https = []
		for hostname in origin_json["HttpHostnames"]:
			origin_http.append(hostname["Name"])
		for hostname in origin_json["HttpsHostnames"]:
			origin_https.append(hostname["Name"])
		origin_record=[directory, origin_http, origin_https, True]
		origins.append(origin_record)

	return( origins )


def cnames_list(AN, platform):
#returns list of cname records, each record is a tuple ("Cname", "Origin directory string", "Directory path")
	cnames = []

	url = 'https://api.edgecast.com/v2/mcc/customers/'+AN+'/cnames/'+platform

	req = requests.get(url, headers = headers)

	if req.status_code != 200:
		return( cnames )

	cnames_json = json.loads(req.text)

	for cname in cnames_json:
		if cname["OriginId"] > 0:
			origin_directory = cname["OriginString"].split('/')			# split directory from root
			cname_tuple = (cname["Name"], origin_directory[2], cname["DirPath"])
		else:
			cname_tuple = (cname["Name"],' ',' ')
		cnames.append(cname_tuple)

	return( cnames )


def main():
	parse_inputs()
	if not all(c in string.hexdigits for c in args.PCC_HexID):
		sys.exit('Invalid PCC ID ', args.PCC_HexID)
	get_config()

	#Get list of all ANs in target PCC
	AN_list = []
	AN_json_list = []
	url = 'https://api.edgecast.com/v2/pcc/customers/all?partnerid='+args.PCC_HexID
	req = requests.get(url, headers = headers)

	if req.status_code != 200:
		sys.exit(f'Cannot get MCC accounts information for PCC {args.PCC_HexID}. Status code {req.status.code} - {req.text}')

	AN_json_list = 	json.loads(req.text)
	for AN_json in AN_json_list:
		AN_list.append(AN_json["HexId"])

	if len(AN_list) == 0:
		sys.exit(f'No MCC accounts reported for the PCC {args.PCC_HexID}')

	#Compiling report
	platforms = [('adn','ADN'),('httpsmall','HTTP Small'),('httplarge','HTTP Large')]

	config_report = [CSV_headers]
	#CSV_headers = ['AN' , 'Account name', 'Platform' ,'CNAME' ,'Origin http', 'Origin https' ]

	resultslog = tqdm.tqdm(total=len(AN_list))

	for AN_ID in AN_list:
		resultslog.write (f'Account {AN_ID}:')

		#get Customer Name for this account
		url = 'https://' + headers['host'] + '/v2/reporting/customers/' + AN_ID + '/customername'
		r = requests.get(url, headers = headers)
		if r.status_code != 200:
			resultslog.write( f'Cannot retrieve customer name for AN {AN_ID}, Status code: {r.status.code}')
			account_name = 'Unknown'
		else:
			account_name = json.loads(r.text).get('AccountName')



		for platform in platforms:

			resultslog.write (f'\t {platform[1]}: ', end="")

			r_origins = origins_list(AN_ID, platform[0])
			r_cnames = cnames_list(AN_ID, platform[0])

			num_origins = len(r_origins)
			num_cnames = len(r_cnames)

			if num_origins == 0:
				resultslog.write(" No origins configured, ", end="")
			else:
				resultslog.write(f'{num_origins} Origins; ', end="")
			if num_cnames == 0:
				resultslog.write(" No cnames configured")
			else:
				resultslog.write(f'{num_cnames} Cnames')

			#add all cnames
			if num_cnames >0 :
				for cname in r_cnames:
					r_line = [AN_ID, account_name, platform[1], cname[0]]
					http_URLs = ''
					https_URLs = ''

					if num_origins >0:
						for origin in r_origins:
							if cname[1] == origin[0]:
								http_URLs = ' '.join(origin[1])
								https_URLs = ' '.join(origin[2])
								origin[3] = False 					# mark origin as not orphan
								break

					r_line.append(http_URLs)
					r_line.append(https_URLs)

					config_report.append(r_line)

			#add orphaned origins
			if num_origins >0:
				for origin in r_origins:
					if origin[3]:
						http_URLs = ' '.join(origin[1])
						https_URLs = ' '.join(origin[2])
						r_line = [AN_ID, account_name, platform[1], ' ', http_URLs, https_URLs]
						config_report.append(r_line)

		resultslog.update(1)

	resultslog.close()

	#write out report as csv file
	report_file_name = 'CNAMEs_and_origins_report_'+dt.now().strftime('%Y-%m-%d_%H-%M')+'.csv'
	report_file = open(report_file_name, 'w', encoding='utf-8')
	report_writer = csv.writer(report_file)
	for line in config_report:
		report_writer.writerow(line)
	report_file.close

	print("\nYour configuration report is in file ", report_file_name)
	print("Done")

if __name__ == '__main__':
	main()






